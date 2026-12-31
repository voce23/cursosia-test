"""La política de contenido (CSP, etapa 50; docs/SEGURIDAD.md): la cabecera, y que ninguna plantilla ni página pida lo que la política prohíbe
(scripts en línea). La prueba de verdad es el navegador (se hizo en Chrome: docs/SEGURIDAD.md); esto vigila que no se rompa sin que nadie se entere.

La política está escrita aquí completa, a propósito, y no leída de settings.py: si alguien la cambia, la prueba lo dice.
"""
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model

from cursos.models import Leccion
from paginas.models import AjustesSitio

RAIZ = Path(__file__).resolve().parent.parent
CLAVE = "clave-de-prueba-123"

POLITICA = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "media-src 'self'; frame-src https://www.youtube-nocookie.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


def directivas(cabecera):
    """{'script-src': ["'self'"], …}"""
    return {partes[0]: partes[1:] for partes in (parte.split() for parte in cabecera.split(";")) if partes}


# --- la cabecera ---


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", ["/", "/cursos/", "/contacto/", "/entrar/", "/registro/", "/recuperar/", "/preguntas/", "/robots.txt", "/salud/", "/pagina-que-no-existe/", "/admin/login/"])
def test_cada_respuesta_trae_la_politica_completa(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta["Content-Security-Policy"] == POLITICA
    assert "Content-Security-Policy-Report-Only" not in respuesta


@pytest.mark.django_db
def test_una_respuesta_con_sesion_tambien_la_trae(alumno_en_sesion):
    assert alumno_en_sesion.get("/cuenta/")["Content-Security-Policy"] == POLITICA


@pytest.mark.django_db
def test_una_respuesta_de_error_del_servidor_tambien_la_trae(client, monkeypatch):
    def fallar(cls):
        raise ZeroDivisionError("a propósito")
    monkeypatch.setattr(AjustesSitio, "cargar", classmethod(fallar))
    client.raise_request_exception = False
    respuesta = client.get("/contacto/")
    assert respuesta.status_code == 500 and respuesta["Content-Security-Policy"] == POLITICA


@pytest.mark.django_db
def test_la_cabecera_es_la_misma_en_cada_pedido_sin_nonce(client):
    primera = client.get("/")["Content-Security-Policy"]
    segunda = client.get("/")["Content-Security-Policy"]
    assert primera == segunda and "nonce" not in primera  # con nonce cambiaría en cada pedido y no se podría guardar en el caché de Cloudflare


def test_no_se_permiten_los_scripts_en_linea_ni_eval_ni_comodines():
    politica = directivas(POLITICA)
    assert politica["script-src"] == ["'self'"]
    todos = [valor for valores in politica.values() for valor in valores]
    assert not {"*", "https:", "http:", "'unsafe-eval'"} & set(todos)
    assert "'unsafe-inline'" not in politica["default-src"]


def test_solo_las_imagenes_pueden_venir_de_data():
    con_data = [nombre for nombre, valores in directivas(POLITICA).items() if "data:" in valores]
    assert con_data == ["img-src"]


def test_el_unico_sitio_externo_que_se_permite_es_el_video_de_youtube():
    externos = {valor for valores in directivas(POLITICA).values() for valor in valores if "://" in valor}
    assert externos == {"https://www.youtube-nocookie.com"}


# --- la cabecera real, con el entorno (settings.py se calcula al importarlo: proceso aparte) ---


def ajustes(**entorno):
    base = {k: v for k, v in os.environ.items() if k != "CSP_SOLO_REPORTAR"}
    codigo = "import json, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); from django.conf import settings; print(json.dumps([settings.SECURE_CSP, settings.SECURE_CSP_REPORT_ONLY, settings.MIDDLEWARE]))"
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env={**base, **entorno}, capture_output=True, text=True)
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def test_por_defecto_la_politica_se_impone_y_no_solo_se_reporta():
    imponer, reportar, _ = ajustes()
    assert imponer["script-src"] == ["'self'"] and reportar == {}


def test_con_la_salida_de_emergencia_solo_se_reporta_y_no_se_bloquea_nada():
    imponer, reportar, _ = ajustes(CSP_SOLO_REPORTAR="True")
    assert imponer == {} and reportar["script-src"] == ["'self'"]


def test_el_middleware_de_la_politica_esta_puesto_despues_del_de_seguridad():
    _, _, middleware = ajustes()
    assert middleware.index("django.middleware.csp.ContentSecurityPolicyMiddleware") == middleware.index("django.middleware.security.SecurityMiddleware") + 1


# --- ninguna plantilla pide lo que la política prohíbe ---


def plantillas():
    carpetas = [RAIZ / "templates", *RAIZ.glob("*/templates")]
    return sorted(archivo for carpeta in carpetas for archivo in carpeta.rglob("*.html"))


def test_se_encuentran_las_plantillas_del_proyecto():
    nombres = {archivo.name for archivo in plantillas()}
    assert {"base.html", "leccion.html", "500.html", "registro.html"} <= nombres


@pytest.mark.parametrize("archivo", plantillas(), ids=lambda a: str(a.relative_to(RAIZ)))
def test_la_plantilla_no_tiene_scripts_en_linea_ni_manejadores_ni_enlaces_javascript(archivo):
    texto = archivo.read_text(encoding="utf-8")
    scripts_en_linea = [m for m in re.findall(r"<script\b[^>]*>", texto, re.IGNORECASE) if "src=" not in m and "application/ld+json" not in m]
    manejadores = re.findall(r"\son[a-z]+\s*=", texto, re.IGNORECASE)
    enlaces_js = re.findall(r"(?:href|src|action)\s*=\s*[\"']\s*javascript:", texto, re.IGNORECASE)
    assert (scripts_en_linea, manejadores, enlaces_js) == ([], [], [])


@pytest.mark.parametrize("archivo", plantillas(), ids=lambda a: str(a.relative_to(RAIZ)))
def test_la_plantilla_no_carga_scripts_ni_hojas_de_otros_sitios(archivo):
    texto = archivo.read_text(encoding="utf-8")
    externos = re.findall(r"<(?:script|link)\b[^>]*\b(?:src|href)\s*=\s*[\"'](?:https?:)?//[^\"']*", texto, re.IGNORECASE)
    assert externos == []


def test_los_marcos_de_las_plantillas_son_solo_el_video_de_youtube():
    marcos = [m for archivo in plantillas() for m in re.findall(r"<iframe\b[^>]*\bsrc\s*=\s*[\"']([^\"']*)", archivo.read_text(encoding="utf-8"), re.IGNORECASE)]
    assert marcos and all(m.startswith("https://www.youtube-nocookie.com/embed/") for m in marcos)


# --- ninguna página de verdad (con sus datos) pide lo que la política prohíbe ---


class Revisor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts_en_linea = []
        self.manejadores = []
        self.externos = []
        self.marcos = []

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        for nombre in atributos:
            if nombre.startswith("on"):
                self.manejadores.append((etiqueta, nombre))
        if etiqueta == "script" and not atributos.get("src") and atributos.get("type") not in ("application/ld+json", "application/json"):
            self.scripts_en_linea.append(atributos)
        carga = atributos.get("src") if etiqueta in ("script", "img") else atributos.get("href") if etiqueta == "link" and any(r in (atributos.get("rel") or "") for r in ("stylesheet", "icon", "preload")) else None
        if (carga or "").startswith(("http://", "https://", "//")):  # un <link rel="canonical"> o un <a> no cargan nada: no cuentan
            self.externos.append((etiqueta, carga))
        if etiqueta == "iframe":
            self.marcos.append(atributos.get("src"))
        for nombre in ("href", "src", "action"):
            if (atributos.get(nombre) or "").strip().lower().startswith("javascript:"):
                self.manejadores.append((etiqueta, nombre))


def revisar(html):
    revisor = Revisor()
    revisor.feed(html)
    return revisor


@pytest.fixture
def dueno_en_sesion(client):
    client.force_login(get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE))
    return client


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", ["/", "/cursos/", "/cursos/python-desde-cero/", "/contacto/", "/entrar/", "/registro/", "/recuperar/", "/preguntas/", "/p/acerca/", "/pagina-que-no-existe/"])
def test_las_paginas_publicas_no_traen_scripts_en_linea(client, curso_publicado, ruta):
    revisor = revisar(client.get(ruta).content.decode())
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])


@pytest.mark.django_db
def test_la_pagina_de_una_leccion_con_video_solo_trae_el_marco_de_youtube(inscrito_en_sesion, curso_publicado):
    una = Leccion.objects.filter(modulo__curso=curso_publicado).first()
    una.url_video = "https://youtu.be/dQw4w9WgXcQ"
    una.save()
    html = inscrito_en_sesion.get(una.get_absolute_url()).content.decode()
    revisor = revisar(html)
    assert revisor.marcos == ["https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"]
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])


@pytest.mark.django_db
def test_la_pagina_de_cuenta_y_los_datos_estructurados_no_traen_scripts_en_linea(alumno_en_sesion, curso_publicado):
    assert revisar(alumno_en_sesion.get("/cuenta/").content.decode()).scripts_en_linea == []
    pagina = revisar(alumno_en_sesion.get("/cursos/python-desde-cero/").content.decode())  # trae <script type="application/ld+json">: un bloque de datos
    assert pagina.scripts_en_linea == []


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", [
    "/admin/", "/admin/estado/", "/admin/cuentas/usuario/", "/admin/cuentas/usuario/add/", "/admin/cuentas/intento/", "/admin/cursos/curso/", "/admin/cursos/curso/add/",
    "/admin/cursos/pedido/", "/admin/cursos/inscripcion/", "/admin/paginas/ajustessitio/", "/admin/paginas/pagina/", "/admin/paginas/pagina/add/",
    "/admin/paginas/correosaliente/", "/admin/paginas/mensajecontacto/", "/admin/auth/group/",
])
def test_las_pantallas_del_panel_no_traen_scripts_en_linea_ni_manejadores(dueno_en_sesion, ruta):
    respuesta = dueno_en_sesion.get(ruta, follow=True)
    assert respuesta.status_code == 200
    revisor = revisar(respuesta.content.decode())
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])


@pytest.mark.django_db
def test_la_pagina_de_importar_lecciones_del_panel_no_trae_scripts_en_linea(dueno_en_sesion, modulo):
    revisor = revisar(dueno_en_sesion.get(f"/admin/cursos/modulo/{modulo.pk}/importar/", follow=True).content.decode())
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])


@pytest.mark.django_db
def test_la_ficha_de_un_pedido_del_panel_no_trae_scripts_en_linea(dueno_en_sesion, pedido):
    revisor = revisar(dueno_en_sesion.get(f"/admin/cursos/pedido/{pedido.pk}/change/").content.decode())
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])


# --- el revisor de arriba de verdad encuentra lo que busca (si no, las pruebas anteriores no probarían nada) ---


@pytest.mark.parametrize("html, esperado", [
    ("<script>alert(1)</script>", "scripts_en_linea"),
    ('<script type="text/javascript">x()</script>', "scripts_en_linea"),
    ('<button onclick="x()">', "manejadores"),
    ('<a href="javascript:x()">', "manejadores"),
    ('<script src="https://otro.com/a.js"></script>', "externos"),
    ('<link rel="stylesheet" href="//otro.com/a.css">', "externos"),
    ('<img src="http://otro.com/a.png">', "externos"),
])
def test_el_revisor_detecta_lo_prohibido(html, esperado):
    assert getattr(revisar(html), esperado)


@pytest.mark.parametrize("html", [
    '<script type="application/ld+json">{"a": 1}</script>', '<script src="/static/a.js"></script>', '<a href="https://otro.com/">enlace</a>',
    '<img src="/logo/?v=1">', '<link rel="stylesheet" href="/static/estilos.css">',
])
def test_el_revisor_no_se_queja_de_lo_permitido(html):
    revisor = revisar(html)
    assert (revisor.scripts_en_linea, revisor.manejadores, revisor.externos) == ([], [], [])
