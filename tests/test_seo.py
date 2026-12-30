"""SEO y velocidad (etapa 42): lo que ven los buscadores y las redes, robots.txt, el mapa del sitio y el logo achicado."""
import io
import json
import re

import pytest
from django.core.files.base import ContentFile
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from PIL import Image

from cursos.models import Curso
from paginas import seo
from paginas.apariencia import logo_para_servir, reducir_logo
from paginas.models import AjustesSitio, Pagina, PreguntaFrecuente

pytestmark = pytest.mark.django_db


def etiqueta(html, patron):
    """El contenido (atributo content) de la primera etiqueta <meta> o <link> que contenga este texto, o None."""
    encontrada = re.search(r"<(?:meta|link)[^>]*" + patron + r'[^>]*?(?:content|href)="([^"]*)"', html)
    return encontrada.group(1) if encontrada else None


def descripcion(html):
    return etiqueta(html, 'name="description"')


def datos_ld(html):
    crudo = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S)
    return json.loads(crudo.group(1)) if crudo else None


def png(tamano=(10, 10), modo="RGB", color=(30, 90, 200), formato="PNG"):
    memoria = io.BytesIO()
    Image.new(modo, tamano, color).save(memoria, formato)
    return memoria.getvalue()


def poner_logo(contenido, nombre="logo.png"):
    ajustes = AjustesSitio.cargar()
    ajustes.logo.save(nombre, ContentFile(contenido), save=True)
    return ajustes


@pytest.fixture
def con_sitio_url(settings):
    settings.SITIO_URL = "https://lms.ejemplo.com"
    return settings.SITIO_URL


# ---------- las funciones sueltas ----------

def test_la_direccion_del_sitio_sale_de_SITIO_URL_cuando_esta_configurada(settings):
    settings.SITIO_URL = "https://lms.ejemplo.com"
    assert seo.base_url(RequestFactory().get("/")) == "https://lms.ejemplo.com"
    assert seo.url_absoluta(RequestFactory().get("/"), "/cursos/") == "https://lms.ejemplo.com/cursos/"


def test_sin_SITIO_URL_la_direccion_sale_del_pedido(settings):
    settings.SITIO_URL = ""
    assert seo.base_url(RequestFactory().get("/")) == "http://testserver"


def test_resumir_deja_igual_un_texto_corto():
    assert seo.resumir("Un texto corto.") == "Un texto corto."


def test_resumir_junta_los_saltos_de_linea_y_los_espacios():
    assert seo.resumir("Primera línea.\n\n   Segunda   línea.") == "Primera línea. Segunda línea."


def test_resumir_corta_en_una_palabra_entera_y_no_pasa_del_limite():
    texto = ("palabrotaso " * 30).strip()  # 12 letras con el espacio: el límite cae a mitad de una palabra
    resumen = seo.resumir(texto, 160)
    assert len(resumen) <= 160
    assert resumen.endswith("…")
    assert resumen[:-1].split(" ")[-1] == "palabrotaso"  # no queda una palabra cortada


@pytest.mark.parametrize("largo, queda_igual", [(159, True), (160, True), (161, False)])
def test_resumir_respeta_el_limite_justo(largo, queda_igual):
    texto = "a" * largo
    assert (seo.resumir(texto, 160) == texto) is queda_igual  # 160 cabe; 161 ya se recorta


def test_resumir_no_termina_en_coma_ni_punto_suelto():
    assert not seo.resumir("uno, " * 60, 20).rstrip("…").endswith(",")


def test_resumir_una_palabra_larguisima_se_corta_en_el_limite():
    assert len(seo.resumir("a" * 500, 160)) == 160


def test_resumir_un_texto_vacio_da_vacio():
    assert seo.resumir("") == "" and seo.resumir(None) == ""


def test_json_ld_escapa_lo_que_podria_cerrar_la_etiqueta_script():
    texto = str(seo.json_ld({"name": "</script><script>alert(1)</script> & más"}))
    assert "<" not in texto and ">" not in texto and "&" not in texto
    assert json.loads(texto)["name"] == "</script><script>alert(1)</script> & más"  # al leerlo, el título vuelve idéntico


def test_json_ld_deja_las_tildes_legibles():
    assert "Programación" in str(seo.json_ld({"name": "Programación"}))


def test_los_datos_del_curso_dicen_que_es_un_curso_y_de_quien_es(curso_publicado):
    datos = json.loads(seo.datos_de_curso(RequestFactory().get("/"), curso_publicado, "Mi academia"))
    assert datos["@type"] == "Course" and datos["name"] == "Python desde cero"
    assert datos["url"] == "http://testserver/cursos/python-desde-cero/"
    assert datos["provider"] == {"@type": "Organization", "name": "Mi academia", "url": "http://testserver/"}


def test_un_curso_gratis_se_declara_gratis_y_uno_de_pago_no_dice_nada_del_precio(curso_publicado):
    pedido = RequestFactory().get("/")
    assert json.loads(seo.datos_de_curso(pedido, curso_publicado, "x"))["isAccessibleForFree"] is True
    curso_publicado.precio = 49
    de_pago = json.loads(seo.datos_de_curso(pedido, curso_publicado, "x"))
    assert "isAccessibleForFree" not in de_pago and "offers" not in de_pago  # la moneda no está definida: no se inventa


# ---------- la cabecera de cada página ----------

def test_el_inicio_usa_el_lema_como_descripcion_si_no_hay_otra(client):
    AjustesSitio.cargar()
    assert descripcion(client.get("/").content.decode()) == "Cursos en línea, a tu ritmo"


def test_el_inicio_usa_la_descripcion_que_el_dueno_escribio(client):
    ajustes = AjustesSitio.cargar()
    ajustes.descripcion_sitio = "Aprende programación con cursos prácticos."
    ajustes.save()
    html = client.get("/").content.decode()
    assert descripcion(html) == "Aprende programación con cursos prácticos."
    assert etiqueta(html, 'property="og:description"') == "Aprende programación con cursos prácticos."


def test_la_descripcion_del_sitio_se_escapa_y_no_rompe_la_etiqueta(client):
    ajustes = AjustesSitio.cargar()
    ajustes.descripcion_sitio = 'Dice "hola" <b>y</b>'
    ajustes.save()
    html = client.get("/").content.decode()
    assert 'content="Dice &quot;hola&quot; &lt;b&gt;y&lt;/b&gt;"' in html
    assert "<b>y</b>" not in html


def test_la_direccion_canonica_no_lleva_parametros_de_consulta(client):
    html = client.get("/cursos/?pagina=2&utm_source=x").content.decode()
    assert etiqueta(html, 'rel="canonical"') == "http://testserver/cursos/"
    assert etiqueta(html, 'property="og:url"') == "http://testserver/cursos/"


def test_la_direccion_canonica_usa_la_del_sitio_cuando_esta_configurada(client, con_sitio_url):
    html = client.get("/cursos/").content.decode()
    assert etiqueta(html, 'rel="canonical"') == "https://lms.ejemplo.com/cursos/"


def test_toda_pagina_publica_dice_su_sitio_idioma_y_tipo_de_tarjeta(client):
    html = client.get("/").content.decode()
    assert etiqueta(html, 'property="og:site_name"') == "Cursosia"
    assert etiqueta(html, 'property="og:locale"') == "es_LA"
    assert etiqueta(html, 'property="og:type"') == "website"
    assert etiqueta(html, 'name="twitter:card"') == "summary"


def test_sin_logo_no_hay_imagen_para_compartir(client):
    AjustesSitio.cargar()
    assert 'property="og:image"' not in client.get("/").content.decode()


def test_con_logo_la_imagen_para_compartir_es_una_direccion_completa_del_logo(client, con_sitio_url):
    ajustes = poner_logo(png())
    imagen = etiqueta(client.get("/").content.decode(), 'property="og:image"')
    assert imagen == "https://lms.ejemplo.com" + ajustes.logo_url
    assert imagen.startswith("https://") and "/logo/?v=logo-" in imagen


def test_la_pagina_de_un_curso_usa_su_resumen_y_su_titulo(client, curso_publicado):
    curso_publicado.resumen = "Aprende Python paso a paso."
    curso_publicado.save()
    html = client.get(curso_publicado.get_absolute_url()).content.decode()
    assert descripcion(html) == "Aprende Python paso a paso."
    assert etiqueta(html, 'property="og:title"') == "Python desde cero"
    assert "Python desde cero · Cursosia" in html  # el <title> sigue igual


def test_la_pagina_de_un_curso_trae_sus_datos_estructurados(client, curso_publicado):
    datos = datos_ld(client.get(curso_publicado.get_absolute_url()).content.decode())
    assert datos["@type"] == "Course" and datos["name"] == "Python desde cero"


def test_un_titulo_con_codigo_no_rompe_los_datos_estructurados(client, curso_publicado):
    curso_publicado.titulo = "</script><script>alert(1)</script>"
    curso_publicado.save()
    html = client.get(curso_publicado.get_absolute_url()).content.decode()
    assert datos_ld(html)["name"] == "</script><script>alert(1)</script>"  # se lee igual...
    assert html.count("<script") == 1  # ...pero en la página no hay ningún script más que el de los datos
    assert "<script>alert(1)" not in html


def test_los_datos_estructurados_solo_estan_en_la_pagina_del_curso(client, curso_publicado):
    for ruta in ("/", "/cursos/", "/contacto/", "/p/acerca/"):
        assert datos_ld(client.get(ruta).content.decode()) is None


def test_una_pagina_del_sitio_usa_el_comienzo_de_su_texto_como_descripcion(client):
    Pagina.objects.create(titulo="Quiénes somos", slug="quienes", publicada=True, contenido="Somos un equipo.\n\n" + "Enseñamos con ejemplos. " * 30)
    html = client.get("/p/quienes/").content.decode()
    resumen = descripcion(html)
    assert resumen.startswith("Somos un equipo. Enseñamos con ejemplos.")
    assert len(resumen) <= 160 and "\n" not in resumen
    assert etiqueta(html, 'property="og:title"') == "Quiénes somos"


def test_una_pagina_sin_texto_usa_la_descripcion_del_sitio(client):
    Pagina.objects.create(titulo="Vacía", slug="vacia", publicada=True, contenido="")
    assert descripcion(client.get("/p/vacia/").content.decode()) == "Cursos en línea, a tu ritmo"


def test_el_catalogo_las_preguntas_y_el_contacto_tienen_su_titulo_para_redes(client):
    assert etiqueta(client.get("/cursos/").content.decode(), 'property="og:title"') == "Cursos"
    assert etiqueta(client.get("/preguntas/").content.decode(), 'property="og:title"') == "Preguntas frecuentes"
    assert etiqueta(client.get("/contacto/").content.decode(), 'property="og:title"') == "Contacto"


# ---------- lo que no debe guardar un buscador ----------

def robots_meta(html):
    return etiqueta(html, 'name="robots"')


PRIVADAS = ["/entrar/", "/registro/"]


@pytest.mark.parametrize("ruta", PRIVADAS)
def test_entrar_y_registro_piden_no_ser_guardadas_con_la_etiqueta_y_la_cabecera(client, ruta):
    respuesta = client.get(ruta)
    assert robots_meta(respuesta.content.decode()) == "noindex, nofollow"
    assert respuesta["X-Robots-Tag"] == "noindex, nofollow"


def test_mi_cuenta_pide_no_ser_guardada(alumno_en_sesion):
    respuesta = alumno_en_sesion.get("/cuenta/")
    assert robots_meta(respuesta.content.decode()) == "noindex, nofollow"
    assert respuesta["X-Robots-Tag"] == "noindex, nofollow"


def test_una_leccion_pide_no_ser_guardada(inscrito_en_sesion, curso_publicado):
    una = curso_publicado.modulos.first().lecciones.first()
    respuesta = inscrito_en_sesion.get(una.get_absolute_url())
    assert robots_meta(respuesta.content.decode()) == "noindex, nofollow"
    assert respuesta["X-Robots-Tag"] == "noindex, nofollow"


@pytest.mark.parametrize("ruta", ["/", "/cursos/", "/contacto/", "/preguntas/", "/p/acerca/"])
def test_las_paginas_publicas_si_se_pueden_guardar(client, ruta):
    respuesta = client.get(ruta)
    assert robots_meta(respuesta.content.decode()) is None
    assert not respuesta.has_header("X-Robots-Tag")


def test_la_pagina_de_un_curso_publicado_se_puede_guardar(client, curso_publicado):
    respuesta = client.get(curso_publicado.get_absolute_url())
    assert robots_meta(respuesta.content.decode()) is None and not respuesta.has_header("X-Robots-Tag")


def test_el_borrador_que_ve_el_dueno_pide_no_ser_guardado(admin_client):
    Pagina.objects.create(titulo="Borrador", slug="borrador", publicada=False, contenido="x")
    assert robots_meta(admin_client.get("/p/borrador/").content.decode()) == "noindex, nofollow"


# ---------- robots.txt ----------

def test_robots_txt_es_texto_plano_y_se_puede_guardar_una_hora(client):
    respuesta = client.get("/robots.txt")
    assert respuesta.status_code == 200
    assert respuesta["Content-Type"] == "text/plain; charset=utf-8"
    assert "max-age=3600" in respuesta["Cache-Control"]


def test_robots_txt_deja_fuera_lo_privado_y_lo_que_no_tiene_contenido_publico(client):
    lineas = client.get("/robots.txt").content.decode().splitlines()
    for debe in ("Disallow: /admin/", "Disallow: /cuenta/", "Disallow: /cursos/*/leccion/", "Disallow: /cursos/*/inscribirse/"):
        assert debe in lineas


def test_robots_txt_no_cierra_el_sitio_entero_ni_esconde_las_paginas_con_noindex(client):
    lineas = client.get("/robots.txt").content.decode().splitlines()
    assert "Disallow: /" not in lineas and "Disallow:" not in lineas
    # entrar y registro llevan noindex: si robots.txt las prohibiera, el buscador no leería el noindex
    assert not any(l.startswith("Disallow: /entrar") or l.startswith("Disallow: /registro") for l in lineas)


def test_robots_txt_dice_donde_esta_el_mapa_del_sitio(client, con_sitio_url):
    assert "Sitemap: https://lms.ejemplo.com/sitemap.xml" in client.get("/robots.txt").content.decode().splitlines()


# ---------- sitemap.xml ----------

def direcciones(client):
    return re.findall(r"<loc>([^<]*)</loc>", client.get("/sitemap.xml").content.decode())


def test_el_mapa_del_sitio_es_xml_y_se_puede_guardar_una_hora(client):
    respuesta = client.get("/sitemap.xml")
    assert respuesta.status_code == 200
    assert respuesta["Content-Type"].startswith("application/xml")
    assert "max-age=3600" in respuesta["Cache-Control"]


def test_el_mapa_incluye_el_inicio_el_catalogo_y_el_contacto(client):
    assert {"http://testserver/", "http://testserver/cursos/", "http://testserver/contacto/"} <= set(direcciones(client))


def test_el_mapa_incluye_los_cursos_publicados_con_su_fecha(client, curso_publicado):
    html = client.get("/sitemap.xml").content.decode()
    assert "<loc>http://testserver/cursos/python-desde-cero/</loc><lastmod>" in html


def test_el_mapa_no_incluye_borradores(client, curso_con_modulos):  # curso_con_modulos es un borrador
    Pagina.objects.create(titulo="Borrador", slug="borrador", publicada=False, contenido="x")
    lista = direcciones(client)
    assert "http://testserver/cursos/python-desde-cero/" not in lista
    assert "http://testserver/p/borrador/" not in lista


def test_el_mapa_incluye_las_paginas_publicadas(client):
    Pagina.objects.update_or_create(slug="privacidad", defaults={"titulo": "Privacidad", "publicada": True, "contenido": "x"})
    assert "http://testserver/p/privacidad/" in direcciones(client)


def test_el_mapa_nunca_incluye_lecciones_ni_lo_privado(client, curso_publicado):
    for direccion in direcciones(client):
        assert "/leccion/" not in direccion
        assert not any(privada in direccion for privada in ("/cuenta/", "/entrar/", "/registro/", "/admin/", "/inscribirse/"))


def test_el_mapa_solo_incluye_las_preguntas_si_hay_alguna_visible(client):
    assert "http://testserver/preguntas/" not in direcciones(client)
    PreguntaFrecuente.objects.create(pregunta="¿Cuánto cuesta?", respuesta="Nada.", orden=1, visible=True)
    assert "http://testserver/preguntas/" in direcciones(client)


def test_el_mapa_usa_la_direccion_del_sitio_cuando_esta_configurada(client, con_sitio_url, curso_publicado):
    lista = direcciones(client)
    assert lista and all(d.startswith("https://lms.ejemplo.com/") for d in lista)


def test_el_mapa_hace_las_mismas_consultas_con_pocos_cursos_que_con_muchos(client, curso_publicado):
    client.get("/sitemap.xml")
    with CaptureQueriesContext(connection) as pocos:
        client.get("/sitemap.xml")
    for numero in range(8):
        Curso.objects.create(titulo=f"Curso {numero}", slug=f"curso-{numero}", resumen="x", publicado=True)
    with CaptureQueriesContext(connection) as muchos:
        client.get("/sitemap.xml")
    assert len(muchos) == len(pocos)


# ---------- el panel ----------

@pytest.mark.panel
def test_la_ficha_de_ajustes_ofrece_la_descripcion_del_sitio(admin_client):
    AjustesSitio.cargar()
    html = admin_client.get("/admin/paginas/ajustessitio/1/change/").content.decode()
    assert "Buscadores y redes sociales" in html and 'name="descripcion_sitio"' in html


@pytest.mark.panel
def test_la_descripcion_se_cambia_desde_el_panel_y_se_ve_en_el_sitio(admin_client, client):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Cursosia", "lema": "x", "texto_inicio": "y", "descripcion_sitio": "Escrita en el panel.", "color_marca": "#2a62ee", "color_fondo": "#f6f7fb", "moneda": "Bs"}
    assert admin_client.post("/admin/paginas/ajustessitio/1/change/", datos).status_code == 302
    assert descripcion(client.get("/").content.decode()) == "Escrita en el panel."


@pytest.mark.panel
def test_el_panel_rechaza_una_descripcion_de_mas_de_160_letras(admin_client):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Cursosia", "lema": "x", "texto_inicio": "y", "descripcion_sitio": "a" * 161, "color_marca": "#2a62ee", "color_fondo": "#f6f7fb", "moneda": "Bs"}
    assert admin_client.post("/admin/paginas/ajustessitio/1/change/", datos).status_code == 200
    assert AjustesSitio.objects.get().descripcion_sitio == ""


# ---------- el logo achicado ----------

def abrir(datos):
    return Image.open(io.BytesIO(datos))


def servido(client):
    respuesta = client.get("/logo/")
    assert respuesta.status_code == 200
    return respuesta


def test_un_logo_enorme_se_sirve_achicado_al_tamano_en_que_se_ve(client):
    original = png((1000, 600))
    poner_logo(original)
    imagen = abrir(servido(client).content)
    assert imagen.height == 72 and imagen.width == 120  # 72 px de alto: el doble de los 36 con que se ve


def test_un_logo_muy_ancho_se_limita_tambien_por_el_ancho(client):
    poner_logo(png((2000, 100)))
    imagen = abrir(servido(client).content)
    assert imagen.width == 360 and imagen.height == 18


def test_el_logo_achicado_conserva_la_proporcion(client):
    poner_logo(png((900, 160)))
    imagen = abrir(servido(client).content)
    assert abs(imagen.width / imagen.height - 900 / 160) < 0.05


def test_un_logo_pesado_viaja_mucho_mas_liviano(client):
    import os

    ruido = Image.frombytes("RGB", (1000, 600), os.urandom(1000 * 600 * 3))
    memoria = io.BytesIO()
    ruido.save(memoria, "PNG", compress_level=1)
    original = memoria.getvalue()
    poner_logo(original)
    assert len(original) > 1_500_000
    assert len(servido(client).content) < len(original) / 20


@pytest.mark.parametrize("medidas, esperadas", [((200, 300), (48, 72)), ((1000, 50), (360, 18)), ((360, 73), (355, 72)), ((361, 72), (360, 72))])
def test_un_logo_que_excede_un_solo_lado_tambien_se_achica(client, medidas, esperadas):
    poner_logo(png(medidas))
    ancho, alto = abrir(servido(client).content).size
    assert (ancho, alto) < medidas or ancho < medidas[0] or alto < medidas[1]  # se achicó
    assert abs(ancho - esperadas[0]) <= 1 and abs(alto - esperadas[1]) <= 1  # alto o ancho de más: basta uno (el redondeo puede variar un píxel)
    assert ancho <= 360 and alto <= 72


@pytest.mark.parametrize("medidas", [(360, 72), (100, 72), (360, 10), (1, 1)])
def test_un_logo_que_cabe_justo_en_el_cuadro_se_sirve_sin_tocar(client, medidas):
    original = png(medidas)
    poner_logo(original)
    assert servido(client).content == original


def test_un_logo_que_ya_es_chico_se_sirve_sin_tocar(client):
    original = png((100, 50))
    poner_logo(original)
    assert servido(client).content == original


def test_el_logo_achicado_conserva_su_formato(client):
    for formato, nombre in (("PNG", "a.png"), ("JPEG", "a.jpg"), ("WEBP", "a.webp")):
        poner_logo(png((600, 300), formato=formato), nombre)
        assert abrir(servido(client).content).format == formato


def test_el_logo_achicado_conserva_la_transparencia(client):
    transparente = Image.new("RGBA", (600, 300), (0, 0, 0, 0))
    memoria = io.BytesIO()
    transparente.save(memoria, "PNG")
    poner_logo(memoria.getvalue())
    imagen = abrir(servido(client).content)
    assert imagen.mode == "RGBA" and imagen.getpixel((0, 0))[3] == 0


def test_un_png_con_paleta_se_achica_suavemente_y_no_a_tirones():
    franjas = Image.new("P", (600, 300))
    franjas.putpalette([255, 255, 255, 0, 0, 0] + [0] * 756)  # solo blanco y negro
    franjas.putdata([x % 2 for _ in range(300) for x in range(600)])  # franjas de un píxel
    memoria = io.BytesIO()
    franjas.save(memoria, "PNG")
    achicado = abrir(reducir_logo(memoria.getvalue(), ".png"))
    assert achicado.height == 72
    # bien achicada, las franjas se mezclan en gris; a tirones (sin pasar a RGBA) quedarían el blanco y el negro puros
    colores = {color for _, color in achicado.convert("RGB").getcolors(maxcolors=100_000)}
    assert colores and not colores & {(255, 255, 255), (0, 0, 0)}


def test_reducir_un_logo_ya_chico_da_none():
    assert reducir_logo(png((50, 30)), ".png") is None


def test_el_logo_achicado_se_guarda_en_memoria_y_no_se_vuelve_a_hacer(client):
    ajustes = poner_logo(png((1000, 600)))
    logo_para_servir.cache_clear()
    servido(client)
    servido(client)
    assert logo_para_servir.cache_info().hits == 1 and logo_para_servir.cache_info().misses == 1
    assert logo_para_servir.cache_info().currsize == 1 and ajustes.logo.name


def test_un_logo_nuevo_se_sirve_nuevo_y_no_el_del_caso_anterior(client):
    poner_logo(png((1000, 600)))
    primero = servido(client).content
    poner_logo(png((600, 600), color=(200, 30, 30)))
    segundo = servido(client).content
    assert primero != segundo and abrir(segundo).size == (72, 72)


def test_el_logo_achicado_mantiene_su_cache_publica_y_su_tipo(client):
    poner_logo(png((1000, 600)))
    respuesta = servido(client)
    assert respuesta["Content-Type"] == "image/png"
    assert "public" in respuesta["Cache-Control"] and "max-age=604800" in respuesta["Cache-Control"]


# ---------- presupuesto de velocidad ----------

@pytest.mark.parametrize("ruta", ["/", "/cursos/", "/contacto/", "/preguntas/", "/p/acerca/"])
def test_una_pagina_publica_pide_un_solo_css_ningun_javascript_y_nada_de_otros_sitios(client, ruta):
    html = client.get(ruta).content.decode()
    assert html.count('rel="stylesheet"') == 1
    assert not re.search(r"<script[^>]*\ssrc=", html)
    assert not re.search(r'<img[^>]*src="https?://', html)  # ni imágenes
    assert not re.search(r'<link rel="(?:stylesheet|icon|preload|preconnect|dns-prefetch)"[^>]*href="https?://', html)  # ni estilos, iconos o fuentes de otros sitios


def test_el_html_del_inicio_se_mantiene_liviano(client):
    assert len(client.get("/").content) < 6_000  # hoy ronda los 3,4 KB; si se duplica, algo se coló


def test_el_html_de_una_pagina_de_curso_se_mantiene_liviano(client, curso_publicado):
    assert len(client.get(curso_publicado.get_absolute_url()).content) < 10_000


def test_robots_txt_no_gasta_consultas(client, django_assert_num_queries):
    with django_assert_num_queries(0):
        client.get("/robots.txt")
