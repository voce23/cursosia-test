"""El logo y los colores del sitio, que el dueño elige desde el panel."""
import io
import os

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from paginas import apariencia
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db

FICHA = "/admin/paginas/ajustessitio/1/change/"


@pytest.fixture(autouse=True)
def ajustes_existentes():
    """La ficha de ajustes del panel existe desde el primer día (hay una sola fila): las pruebas parten de ahí."""
    return AjustesSitio.cargar()


def imagen(formato="PNG", tamano=(40, 20), color="red"):
    memoria = io.BytesIO()
    Image.new("RGB", tamano, color).save(memoria, formato)
    return memoria.getvalue()


def subida(nombre, contenido):
    return SimpleUploadedFile(nombre, contenido)


def poner_logo(nombre="logo.png", contenido=None):
    ajustes = AjustesSitio.cargar()
    ajustes.logo = subida(nombre, contenido if contenido is not None else imagen())
    ajustes.save()
    return ajustes


# --- el nombre con que se guarda el logo ---


def test_el_logo_se_guarda_con_un_nombre_del_sitio_y_no_el_del_navegador():
    ruta = apariencia.ruta_logo(None, "MI LOGO (final) ../../x.PNG")
    assert ruta.startswith("sitio/logo-") and ruta.endswith(".png")
    assert "final" not in ruta and ".." not in ruta


def test_una_extension_que_no_es_de_imagen_no_se_conserva():
    assert "." not in apariencia.ruta_logo(None, "logo.exe")


def test_dos_logos_nunca_tienen_el_mismo_nombre():
    assert apariencia.ruta_logo(None, "a.png") != apariencia.ruta_logo(None, "a.png")


# --- qué se acepta como logo ---


@pytest.mark.parametrize("formato,nombre", [("PNG", "logo.png"), ("JPEG", "logo.jpg"), ("JPEG", "logo.JPEG"), ("WEBP", "logo.webp")])
def test_un_logo_png_jpg_o_webp_verdadero_pasa(formato, nombre):
    apariencia.validar_logo(subida(nombre, imagen(formato)))


@pytest.mark.parametrize("nombre,contenido,codigo", [
    ("logo.png", b"MZ\x90\x00 no soy una imagen", "no_es_imagen"),
    ("logo.png", imagen("PNG")[:60], "no_es_imagen"),  # una imagen cortada a la mitad
    ("logo.gif", imagen("GIF"), "formato"),
    ("logo.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "formato"),
    ("logo", imagen("PNG"), "formato"),
    ("logo.jpg", imagen("PNG"), "no_coincide"),  # un PNG disfrazado de JPG
    ("logo.png", imagen("WEBP"), "no_coincide"),
])
def test_lo_que_no_es_un_logo_valido_no_pasa(nombre, contenido, codigo):
    with pytest.raises(ValidationError) as error:
        apariencia.validar_logo(subida(nombre, contenido))
    assert error.value.code == codigo


def test_un_logo_de_mas_de_2_mb_no_pasa():
    ruido = Image.frombytes("RGB", (900, 900), os.urandom(900 * 900 * 3))
    memoria = io.BytesIO()
    ruido.save(memoria, "PNG")
    assert len(memoria.getvalue()) > 2 * 1024 * 1024
    with pytest.raises(ValidationError) as error:
        apariencia.validar_logo(subida("logo.png", memoria.getvalue()))
    assert error.value.code == "muy_grande"


def test_un_logo_de_mas_de_2000_pixeles_de_lado_no_pasa():
    with pytest.raises(ValidationError) as error:
        apariencia.validar_logo(subida("logo.png", imagen("PNG", (2001, 10))))
    assert error.value.code == "muy_grande"


def test_un_logo_de_justo_2000_pixeles_pasa():
    apariencia.validar_logo(subida("logo.png", imagen("PNG", (2000, 10))))


def test_un_logo_ya_guardado_no_se_revisa_otra_vez():
    ajustes = poner_logo()
    os.remove(ajustes.logo.path)  # si se volviera a revisar, abrirlo fallaría
    apariencia.validar_logo(AjustesSitio.cargar().logo)


# --- los colores ---


@pytest.mark.parametrize("valor", [apariencia.COLOR_MARCA_POR_DEFECTO, "#ABCDEF", "#000000", "#ffffff"])
def test_los_colores_rrggbb_son_validos(valor):
    assert apariencia.es_color(valor)


@pytest.mark.parametrize("valor", ["red", "#fff", "#12345g", "2f6bff", "#2f6bff;} body{display:none", "url(x)", "#2f6bff ", "", None])
def test_lo_que_no_es_rrggbb_no_es_un_color(valor):
    assert not apariencia.es_color(valor)


def test_un_color_mal_escrito_se_cambia_por_el_de_siempre():
    assert apariencia.color_o_defecto("red;}", "#111111") == "#111111"
    assert apariencia.color_o_defecto(apariencia.COLOR_MARCA_POR_DEFECTO, "#111111") == apariencia.COLOR_MARCA_POR_DEFECTO


def test_el_contraste_va_de_1_a_21():
    assert apariencia.contraste("#000000", "#ffffff") == pytest.approx(21)
    assert apariencia.contraste(apariencia.COLOR_MARCA_POR_DEFECTO, apariencia.COLOR_MARCA_POR_DEFECTO) == pytest.approx(1)


def test_sobre_un_fondo_oscuro_el_texto_es_blanco_y_sobre_uno_claro_es_oscuro():
    assert apariencia.color_sobre("#1b1b4b") == "#ffffff"
    assert apariencia.color_sobre("#ffee00") == apariencia.COLOR_DEL_TEXTO


def test_los_colores_de_siempre_no_dan_avisos_de_contraste():
    assert apariencia.avisos_de_contraste(apariencia.COLOR_MARCA_POR_DEFECTO, apariencia.COLOR_FONDO_POR_DEFECTO) == []


def test_una_marca_casi_igual_al_fondo_da_aviso():
    assert len(apariencia.avisos_de_contraste("#f0f0f8", "#f6f7fb")) == 1


def test_un_fondo_oscuro_da_aviso_porque_el_texto_es_oscuro():
    assert any("texto oscuro" in aviso for aviso in apariencia.avisos_de_contraste("#ffffff", "#101030"))


# --- el sitio con logo y colores ---


def test_sin_logo_se_usa_el_de_siempre_tambien_como_icono_de_la_pestaña(client):
    html = client.get("/").content.decode()
    assert "/static/img/logo.svg" in html
    assert '<link rel="icon" href="/static/img/logo.svg" type="image/svg+xml">' in html  # sin esto el navegador pide /favicon.ico y recibe un 404


def test_con_logo_la_cabecera_y_la_pestaña_lo_usan(client):
    ajustes = poner_logo()
    html = client.get("/").content.decode()
    assert f'src="{ajustes.logo_url}"' in html
    assert f'<link rel="icon" href="{ajustes.logo_url}">' in html
    assert "/static/img/logo.svg" not in html


def cabecera(client):
    return client.get("/").content.decode().split('<a class="marca"')[1].split("</a>")[0]


def test_con_logo_el_nombre_sale_junto_a_el_por_defecto(client):
    poner_logo()
    assert "<span>yase</span>" in cabecera(client)


def test_el_dueño_puede_ocultar_el_nombre_junto_al_logo(client):
    ajustes = poner_logo()
    ajustes.nombre_junto_al_logo = False
    ajustes.save()
    assert "<span>" not in cabecera(client)


def test_sin_logo_el_nombre_sale_aunque_la_casilla_este_desmarcada(client):
    AjustesSitio.objects.update(nombre_junto_al_logo=False)
    assert "<span>yase</span>" in cabecera(client)


def test_los_colores_elegidos_llegan_al_css(client):
    AjustesSitio.objects.update_or_create(pk=1, defaults={"color_marca": "#aa2200", "color_fondo": "#fff8e8"})
    html = client.get("/").content.decode()
    assert "--color-marca: #aa2200" in html and "--color-fondo: #fff8e8" in html


def test_un_color_mal_escrito_en_la_base_no_llega_al_css(client):
    AjustesSitio.objects.update(color_marca="red;}p{", color_fondo="url(x)")  # la columna solo admite 7 caracteres: lo justo para una trampa corta
    html = client.get("/").content.decode()
    assert "red;}" not in html and "url(x)" not in html
    assert f"--color-marca: {apariencia.COLOR_MARCA_POR_DEFECTO}" in html and "--color-fondo: #f6f7fb" in html


def test_el_texto_de_los_botones_se_adapta_a_la_marca(client):
    AjustesSitio.objects.update_or_create(pk=1, defaults={"color_marca": "#ffee00"})
    assert f"--color-sobre-marca: {apariencia.COLOR_DEL_TEXTO}" in client.get("/").content.decode()
    AjustesSitio.objects.update(color_marca="#1b1b4b")
    assert "--color-sobre-marca: #ffffff" in client.get("/").content.decode()


def test_el_modelo_rechaza_un_color_que_no_es_rrggbb():
    with pytest.raises(ValidationError) as error:
        AjustesSitio(color_marca="rojo").full_clean()
    assert "color_marca" in error.value.message_dict


# --- la vista pública del logo ---


def test_sin_logo_la_direccion_del_logo_da_404(client):
    assert client.get("/logo/").status_code == 404


def test_cualquiera_ve_el_logo_idéntico_al_que_se_subio(client):
    contenido = imagen("PNG")
    poner_logo(contenido=contenido)
    respuesta = client.get("/logo/")  # sin sesión: el logo es público
    assert respuesta.status_code == 200
    assert respuesta.content == contenido  # un logo que ya es chico se sirve sin tocar


@pytest.mark.parametrize("formato,nombre,tipo", [("PNG", "a.png", "image/png"), ("JPEG", "a.jpg", "image/jpeg"), ("WEBP", "a.webp", "image/webp")])
def test_el_logo_sale_con_su_tipo(client, formato, nombre, tipo):
    poner_logo(nombre, imagen(formato))
    assert client.get("/logo/")["Content-Type"] == tipo


def test_el_logo_se_puede_guardar_en_la_cache_del_navegador_y_no_se_adivina_su_tipo(client):
    poner_logo()
    respuesta = client.get("/logo/")
    assert "public" in respuesta["Cache-Control"] and "max-age=604800" in respuesta["Cache-Control"]
    assert respuesta["X-Content-Type-Options"] == "nosniff"


def test_si_el_archivo_del_logo_falta_en_el_disco_da_404(client):
    ajustes = poner_logo()
    os.remove(ajustes.logo.path)
    assert client.get("/logo/").status_code == 404


def test_un_logo_nuevo_cambia_la_direccion_para_que_el_navegador_no_muestre_el_viejo():
    primero = poner_logo().logo_url
    segundo = poner_logo("otro.png", imagen("PNG", (10, 10))).logo_url
    assert primero != segundo


def test_tener_un_logo_no_publica_el_resto_de_media(client):
    ajustes = poner_logo()
    assert client.get("/media/" + ajustes.logo.name).status_code == 404
    assert client.get("/media/").status_code == 404


# --- el panel ---


def datos(**cambios):
    base = {"nombre_sitio": "Cursosia", "lema": "Lema", "texto_inicio": "Hola", "color_marca": apariencia.COLOR_MARCA_POR_DEFECTO, "color_fondo": "#f6f7fb", "moneda": "Bs"}
    base.update(cambios)
    return base


def test_la_ficha_ofrece_el_selector_de_color_y_el_campo_del_logo(admin_client):
    AjustesSitio.cargar()
    html = admin_client.get(FICHA).content.decode()
    assert 'type="color"' in html and 'name="logo"' in html and "Apariencia" in html


def test_el_dueño_sube_un_logo_y_el_sitio_lo_usa(admin_client, client):
    respuesta = admin_client.post(FICHA, datos(logo=subida("mi-logo.png", imagen("PNG"))))
    assert respuesta.status_code == 302
    assert AjustesSitio.cargar().logo.name.startswith("sitio/logo-")
    assert "/logo/?v=" in client.get("/").content.decode()


def test_el_panel_rechaza_un_archivo_que_solo_tiene_nombre_de_imagen(admin_client):
    html = admin_client.post(FICHA, datos(logo=subida("logo.png", b"MZ no soy una imagen"))).content.decode()
    assert "Error" in html
    assert not AjustesSitio.cargar().logo


def test_el_panel_rechaza_un_svg(admin_client):
    admin_client.post(FICHA, datos(logo=subida("logo.svg", b"<svg><script>alert(1)</script></svg>")))
    assert not AjustesSitio.cargar().logo


def test_el_panel_rechaza_un_color_que_no_es_rrggbb(admin_client):
    admin_client.post(FICHA, datos(color_marca="rojo"))
    assert AjustesSitio.cargar().color_marca == apariencia.COLOR_MARCA_POR_DEFECTO


def test_el_dueño_cambia_los_colores_y_se_ven_en_el_sitio(admin_client, client):
    admin_client.post(FICHA, datos(color_marca="#aa2200", color_fondo="#fff8e8"))
    html = client.get("/").content.decode()
    assert "--color-marca: #aa2200" in html and "--color-fondo: #fff8e8" in html


def test_el_panel_avisa_pero_no_impide_guardar_unos_colores_que_se_leen_mal(admin_client):
    html = admin_client.post(FICHA, datos(color_marca="#f0f0f8"), follow=True).content.decode()
    assert "casi no se distingue" in html
    assert AjustesSitio.cargar().color_marca == "#f0f0f8"


def test_con_los_colores_de_siempre_el_panel_no_da_avisos_de_contraste(admin_client):
    html = admin_client.post(FICHA, datos(), follow=True).content.decode()
    assert "casi no se distingue" not in html and "casi no se lee" not in html


def test_el_panel_muestra_el_logo_actual_por_la_direccion_publica_y_no_por_media(admin_client):
    poner_logo()
    html = admin_client.get(FICHA).content.decode()
    assert "/logo/?v=" in html
    assert "/media/" not in html


def test_quitar_el_logo_devuelve_el_de_siempre(admin_client, client):
    poner_logo()
    admin_client.post(FICHA, datos(**{"logo-clear": "on"}))
    assert not AjustesSitio.cargar().logo
    assert "/static/img/logo.svg" in client.get("/").content.decode()
