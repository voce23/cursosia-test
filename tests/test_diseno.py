"""El diseño que se puede comprobar sin navegador (etapa 41): la estructura de la página, el menú y la accesibilidad básica.

Lo que depende de los píxeles (que nada se desborde en 320 px, que los botones midan 44 px) se revisa en Chrome real; ver docs/DISENO.md.
"""
import re
from types import SimpleNamespace

import pytest
from django.urls import reverse

from paginas.context_processors import es_actual
from paginas.models import ItemMenu, Pagina

pytestmark = pytest.mark.django_db

# páginas que cualquiera ve: todas deben tener la misma estructura base
PUBLICAS = ["/", "/cursos/", "/preguntas/", "/contacto/", "/entrar/", "/registro/", "/p/acerca/"]


@pytest.fixture
def html_de(client):
    return lambda ruta: client.get(ruta).content.decode()


def item(destino, url):
    return SimpleNamespace(destino=destino, url=url)


# ---------- lo que lleva toda página ----------

@pytest.mark.parametrize("ruta", PUBLICAS)
def test_toda_pagina_publica_tiene_un_solo_titulo_principal(html_de, ruta):
    assert len(re.findall(r"<h1[\s>]", html_de(ruta))) == 1


def test_la_pagina_se_ajusta_al_ancho_del_celular_y_deja_acercar(html_de):
    html = html_de("/")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in html
    assert "user-scalable" not in html and "maximum-scale" not in html  # bloquear el zoom impide leer a quien ve poco


def test_la_pagina_declara_su_idioma(html_de):
    assert '<html lang="es">' in html_de("/")


def test_el_enlace_para_saltar_al_contenido_es_lo_primero_y_apunta_a_algo_que_existe(html_de):
    html = html_de("/cursos/")
    cuerpo = html.split("<body>", 1)[1]
    assert re.match(r'\s*<a class="saltar" href="#contenido">Saltar al contenido</a>', cuerpo)
    assert html.count('id="contenido"') == 1
    assert re.search(r'<main[^>]*id="contenido"[^>]*tabindex="-1"', html)  # sin tabindex el salto no mueve el foco


def test_el_menu_principal_esta_etiquetado_y_hay_uno_solo(html_de):
    html = html_de("/")
    assert html.count('<nav class="menu" aria-label="Principal">') == 1
    assert html.count("<nav") == 1


def test_el_boton_del_menu_en_celular_es_una_casilla_con_su_etiqueta_antes_del_menu(html_de):
    html = html_de("/")
    casilla = html.index('<input type="checkbox" id="menu-abrir" class="menu-check">')
    etiqueta = html.index('<label for="menu-abrir" class="menu-boton">')
    menu = html.index('<nav class="menu"')
    assert casilla < etiqueta < menu  # el CSS usa «:checked + etiqueta» y «:checked ~ menú»: el orden importa
    assert "<script" not in html  # el menú no necesita JavaScript


def test_salir_sigue_siendo_un_formulario_con_post(client, alumno):
    client.force_login(alumno)
    html = client.get("/").content.decode()
    assert re.search(r'<form method="post" action="/salir/" class="salir">', html)


# ---------- la página donde estás ----------

def actuales(html):
    return re.findall(r'<a href="[^"]*" aria-current="page"[^>]*>([^<]*)</a>', html)


def test_en_el_inicio_solo_el_inicio_esta_marcado(html_de):
    assert actuales(html_de("/")) == ["Inicio"]


def test_en_el_catalogo_solo_cursos_esta_marcado_en_el_menu(html_de):
    menu = html_de("/cursos/").split('<nav class="menu" aria-label="Principal">')[1].split("</nav>")[0]
    assert actuales(menu) == ["Cursos"]


def test_en_el_catalogo_el_filtro_marca_cual_esta_activo(html_de):
    filtros = lambda ruta: actuales(html_de(ruta).split('<nav class="filtros"')[1].split("</nav>")[0])
    assert filtros("/cursos/") == ["Todos"]
    assert filtros("/cursos/?precio=gratis") == ["Gratis"]
    assert filtros("/cursos/?precio=pago") == ["De pago"]
    assert filtros("/cursos/?precio=cualquier-cosa") == ["Todos"]  # un valor raro se ignora: se muestran todos


def test_dentro_de_un_curso_y_de_una_leccion_sigue_marcado_cursos(client, alumno, curso_publicado, inscrito_en_sesion):
    una = curso_publicado.modulos.first().lecciones.first()
    assert actuales(client.get(curso_publicado.get_absolute_url()).content.decode()) == ["Cursos"]
    assert actuales(client.get(una.get_absolute_url()).content.decode()) == ["Cursos"]


def test_en_una_pagina_del_sitio_solo_su_elemento_esta_marcado(html_de):
    assert actuales(html_de("/p/acerca/")) == ["Acerca de"]


def test_en_una_pagina_sin_elemento_en_el_menu_ninguno_esta_marcado(html_de):
    Pagina.objects.update_or_create(slug="privacidad", defaults={"titulo": "Privacidad", "contenido": "x", "publicada": True})
    assert actuales(html_de("/p/privacidad/")) == []


def test_un_enlace_a_otro_sitio_nunca_se_marca_como_pagina_actual(html_de):
    ItemMenu.objects.create(etiqueta="Blog", destino="externo", url_externa="https://ejemplo.com/", orden=9, visible=True)
    html = html_de("/")
    assert 'href="https://ejemplo.com/"' in html
    assert actuales(html) == ["Inicio"]


@pytest.mark.parametrize(
    "elemento, ruta, esperado",
    [
        (item("inicio", "/"), "/", True),
        (item("inicio", "/"), "/cursos/", False),  # «/» es prefijo de todo: el inicio solo cuenta en «/»
        (item("cursos", "/cursos/"), "/cursos/", True),
        (item("cursos", "/cursos/"), "/cursos/python/leccion/3/", True),
        (item("cursos", "/cursos/"), "/contacto/", False),
        (item("contacto", "/contacto/"), "/contacto/", True),
        (item("pagina", "/p/acerca/"), "/p/acerca/", True),
        (item("pagina", "/p/acerca/"), "/p/acerca-de-nosotros/", False),  # parecida no es la misma
        (item("externo", "https://ejemplo.com/"), "/", False),
        (item("externo", "/cursos/"), "/cursos/", False),  # aunque la dirección externa se parezca a una interna
    ],
)
def test_es_actual_distingue_la_pagina_donde_estas(elemento, ruta, esperado):
    assert es_actual(elemento, ruta) is esperado


def test_marcar_la_pagina_actual_no_agrega_consultas(client, django_assert_num_queries):
    client.get("/cursos/")  # la primera visita crea la fila de ajustes: no se mide
    with django_assert_num_queries(4):  # ajustes, menú, páginas del pie y la lista de cursos: las mismas que antes de marcar la página actual
        client.get("/cursos/")


# ---------- el CSS ----------

@pytest.fixture
def css(settings):
    from pathlib import Path

    return (Path(settings.BASE_DIR) / "static" / "css" / "estilos.css").read_text()


def regla(css, selector):
    """El texto de TODAS las reglas que empiezan con este selector (sin las llaves), juntas; '' si no hay ninguna."""
    return " ".join(re.findall(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css))


def test_el_css_pliega_el_menu_en_pantallas_pequenas(css):
    assert "@media (max-width: 56rem)" in css
    assert "display: none" in regla(css, ".menu")  # dentro de esa media query el menú empieza cerrado
    assert "display: flex" in regla(css, ".menu-check:checked ~ .menu")  # y la casilla lo abre


def test_el_css_hace_que_los_botones_ocupen_el_ancho_del_celular(css):
    assert "@media (max-width: 30rem)" in css
    assert "width: 100%" in regla(css, ".boton, a.boton")


def test_el_css_da_foco_visible_a_todo_y_al_enlace_de_salto(css):
    assert "outline" in regla(css, ":focus-visible")
    assert "top: 0.5rem" in regla(css, ".saltar:focus")  # el enlace de salto aparece al recibir el foco


def test_el_css_parte_las_palabras_largas_en_vez_de_ensanchar_la_pagina(css):
    assert "overflow-wrap: anywhere" in regla(css, ".contenido")
    assert "min-height: 44px" in regla(css, ".boton")  # y los botones son fáciles de tocar


def test_el_css_hace_que_todas_las_paginas_ocupen_al_menos_el_80_por_ciento_de_la_pantalla(css):
    assert "--ancho-pagina: max(72rem, 80vw)" in regla(css, ":root")  # nunca menos de 72 rem, y en pantallas grandes el 80 % del ancho
    assert "var(--ancho-pagina)" in regla(css, ".contenido")  # el contenido de TODAS las páginas usa esa medida…
    assert "var(--ancho-pagina)" in regla(css, ".cabecera") and "var(--ancho-pagina)" in regla(css, ".pie")  # …y la cabecera y el pie, la misma


def test_ninguna_pagina_rediseniada_sigue_marcada_como_angosta(html_de):
    """`contenido--angosto` es una salida temporal de las páginas sin su diseño ancho (etapas 60 y 61). El catálogo ya está rediseñado: no la lleva."""
    assert "contenido--angosto" not in html_de("/cursos/")


# ---------- la letra del sitio y lo que la página pide (etapa 59) ----------

def test_la_letra_es_un_archivo_propio_con_su_licencia_y_pesa_poco(settings):
    from pathlib import Path

    fuentes = Path(settings.BASE_DIR) / "static" / "fonts"
    archivo = fuentes / "plus-jakarta-sans-latin-wght-normal.woff2"
    assert archivo.read_bytes()[:4] == b"wOF2"  # un woff2 de verdad, no una página de error guardada con esa extensión
    assert archivo.stat().st_size < 60 * 1024  # una sola fuente variable: unos 28 KB
    licencia = (fuentes / "OFL-PlusJakartaSans.txt").read_text(encoding="utf-8")
    assert "SIL Open Font License" in licencia  # la licencia viaja con la fuente


def test_el_css_declara_la_letra_y_la_usa_en_todo_el_sitio(css):
    declaracion = regla(css, "@font-face")
    assert 'font-family: "Plus Jakarta Sans"' in declaracion and "font-display: swap" in declaracion
    assert "font-weight: 200 800" in declaracion  # fuente variable: todos los pesos con un solo archivo
    assert "Plus Jakarta Sans" in regla(css, ":root") and "var(--letra)" in regla(css, "body")


def test_la_pagina_precarga_la_letra_del_propio_sitio(html_de):
    html = html_de("/")
    assert '<link rel="preload" href="/static/fonts/plus-jakarta-sans-latin-wght-normal.woff2" as="font" type="font/woff2" crossorigin>' in html
    assert html.index('rel="preload"') < html.index('rel="stylesheet"')  # se empieza a bajar antes de que llegue el CSS


DESCARGAS = re.compile(
    r'<(?:script|img|iframe|source|video|audio)\b[^>]*?\bsrc="(?:https?:)?//'  # lo que el navegador BAJA: scripts, imágenes, marcos, medios…
    r'|<link\b[^>]*?\brel="(?:stylesheet|preload|modulepreload|icon|prefetch)"[^>]*?\bhref="(?:https?:)?//'  # …y las hojas de estilo, las precargas y los íconos
)


@pytest.mark.parametrize("ruta", PUBLICAS)
def test_ninguna_pagina_publica_pide_recursos_a_otro_sitio(html_de, ruta):
    """La política de privacidad dice «sin scripts de terceros» y la CSP solo deja pasar al propio sitio: ni letra, ni CSS, ni imágenes de afuera.

    Las direcciones (`<link rel="canonical">`, `og:url`) sí llevan el dominio completo: no se bajan, solo dicen cuál es la página.
    """
    assert not DESCARGAS.findall(html_de(ruta))


def test_la_prueba_de_recursos_externos_si_detecta_uno():
    """Una prueba que nunca falla no vigila nada: se comprueba que el patrón reconoce lo que debe reconocer y deja pasar lo demás."""
    assert DESCARGAS.search('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">')
    assert DESCARGAS.search('<script src="//cdn.ejemplo.com/a.js"></script>')
    assert DESCARGAS.search('<img class="x" src="https://otro.sitio/foto.png" alt="">')
    assert DESCARGAS.search('<link rel="preload" href="https://fonts.gstatic.com/a.woff2" as="font">')
    assert not DESCARGAS.search('<link rel="canonical" href="https://lms.yase.my/cursos/">')
    assert not DESCARGAS.search('<link rel="stylesheet" href="/static/css/estilos.css">')
    assert not DESCARGAS.search('<img src="/cursos/python/portada/?v=abc" alt="">')


def test_el_css_no_pide_nada_a_otro_sitio(css):
    assert "@import" not in css
    assert not re.search(r"url\(\s*['\"]?(https?:)?//", css)
