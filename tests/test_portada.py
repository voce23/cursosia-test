"""La portada de un curso (etapa 59): se sube desde el panel, se revisa por dentro, se sirve achicada por una vista pública y nada más de media/ se publica."""
import importlib
import io
import os

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from cursos import portadas
from cursos.models import Curso
from cursos.roles import GRUPO_INSTRUCTOR
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db


def imagen(formato="PNG", tamano=(40, 20), color="red"):
    memoria = io.BytesIO()
    Image.new("RGB", tamano, color).save(memoria, formato)
    return memoria.getvalue()


def dos_mitades(formato="PNG", tamano=(2000, 1000), izquierda="red", derecha="blue", exif=None):
    """Una imagen roja a la izquierda y azul a la derecha: sirve para ver QUÉ parte se conserva al recortar."""
    base = Image.new("RGB", tamano, izquierda)
    base.paste(Image.new("RGB", (tamano[0] // 2, tamano[1]), derecha), (tamano[0] // 2, 0))
    memoria = io.BytesIO()
    extras = {"exif": exif} if exif else {}
    base.save(memoria, formato, **extras)
    return memoria.getvalue()


def poner_portada(curso, nombre="portada.png", contenido=None):
    curso.imagen = SimpleUploadedFile(nombre, contenido if contenido is not None else imagen())
    curso.save()
    return curso


def abrir(bytes_):
    return Image.open(io.BytesIO(bytes_))


# --- el nombre con que se guarda ---


def test_la_portada_se_guarda_con_un_nombre_del_sitio_y_no_el_del_navegador():
    ruta = portadas.ruta_portada(None, "MI PORTADA (final) ../../x.PNG")
    assert ruta.startswith("portadas/curso-") and ruta.endswith(".png")
    assert "final" not in ruta and ".." not in ruta


def test_una_extension_que_no_es_de_imagen_no_se_conserva_en_la_portada():
    assert "." not in portadas.ruta_portada(None, "portada.exe")


def test_dos_portadas_nunca_tienen_el_mismo_nombre():
    assert portadas.ruta_portada(None, "a.png") != portadas.ruta_portada(None, "a.png")


# --- qué se acepta como portada ---


@pytest.mark.parametrize("formato,nombre", [("PNG", "a.png"), ("JPEG", "a.jpg"), ("JPEG", "a.jpeg"), ("WEBP", "a.webp")])
def test_acepta_una_imagen_de_verdad_en_los_tres_formatos(formato, nombre):
    portadas.validar_portada(SimpleUploadedFile(nombre, imagen(formato)))


def test_una_portada_de_mas_de_dos_megas_no_pasa():
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile("a.png", b"x" * (2 * 1024 * 1024 + 1)))
    assert error.value.code == "muy_grande"


def test_una_portada_de_exactamente_dos_megas_no_se_rechaza_por_el_peso():
    # el peso límite pasa; lo que falla después es que esos bytes no son una imagen (otro motivo, otra revisión)
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile("a.png", b"x" * (2 * 1024 * 1024)))
    assert error.value.code == "no_es_imagen"


@pytest.mark.parametrize("nombre", ["a.gif", "a.svg", "a.pdf", "a", "a.exe"])
def test_solo_se_aceptan_png_jpg_y_webp(nombre):
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile(nombre, imagen()))
    assert error.value.code == "formato"


def test_un_archivo_que_dice_ser_png_pero_no_es_una_imagen_no_pasa():
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile("a.png", b"<svg onload=alert(1)></svg>"))
    assert error.value.code == "no_es_imagen"


def test_una_extension_que_no_coincide_con_el_contenido_no_pasa():
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile("a.png", imagen("JPEG")))
    assert error.value.code == "no_coincide"


def test_una_portada_de_mas_de_3000_pixeles_de_lado_no_pasa():
    with pytest.raises(ValidationError) as error:
        portadas.validar_portada(SimpleUploadedFile("a.png", imagen("PNG", (3001, 10))))
    assert error.value.code == "muy_grande"
    portadas.validar_portada(SimpleUploadedFile("a.png", imagen("PNG", (3000, 10))))  # justo en el límite, pasa


def test_una_portada_ya_guardada_no_se_revisa_otra_vez():
    archivo = SimpleUploadedFile("a.exe", b"basura")
    archivo._committed = True
    portadas.validar_portada(archivo)


# --- cómo se achica ---


@pytest.mark.parametrize("tamano", [(2000, 1000), (400, 1200), (960, 540), (100, 100), (3000, 3000)])
def test_toda_portada_sale_como_webp_de_960_por_540(tamano):
    salida = abrir(portadas.reducir_portada(imagen("PNG", tamano)))
    assert salida.format == "WEBP" and salida.size == (960, 540)


def test_al_recortar_se_conserva_el_centro_y_no_se_deforma():
    salida = abrir(portadas.reducir_portada(dos_mitades())).convert("RGB")
    rojo, azul = salida.getpixel((20, 270)), salida.getpixel((940, 270))
    assert rojo[0] > 200 > rojo[2] and azul[2] > 200 > azul[0]  # izquierda roja, derecha azul: no se volteó ni se mezcló
    borde = salida.getpixel((470, 270)), salida.getpixel((490, 270))
    assert borde[0][0] > borde[0][2] and borde[1][2] > borde[1][0]  # la mitad sigue en el medio: el recorte fue parejo


def test_una_foto_de_celular_girada_se_endereza():
    exif = Image.Exif()
    exif[0x0112] = 3  # orientación «girada 180°»: el navegador la mostraría al revés
    salida = abrir(portadas.reducir_portada(dos_mitades("JPEG", (2000, 1000), exif=exif.tobytes()))).convert("RGB")
    izquierda = salida.getpixel((20, 270))
    assert izquierda[2] > izquierda[0]  # después de enderezar, el azul quedó a la izquierda


def test_la_transparencia_se_rellena_de_blanco_y_no_de_negro():
    memoria = io.BytesIO()
    Image.new("RGBA", (600, 300), (0, 0, 0, 0)).save(memoria, "PNG")
    pixel = abrir(portadas.reducir_portada(memoria.getvalue())).convert("RGB").getpixel((480, 270))
    assert min(pixel) > 240


# --- las iniciales y el color de la portada sin imagen ---


@pytest.mark.parametrize("titulo,esperado", [
    ("Curso de prueba: tu primer sitio", "CP"),
    ("¿Qué es Django?", "QD"),
    ("Python desde cero", "PD"),
    ("IA", "I"),
    ("", "•"),
    ("   ", "•"),
])
def test_las_iniciales_salen_de_las_dos_primeras_palabras_con_sentido(titulo, esperado):
    assert portadas.iniciales_de(titulo) == esperado


def test_el_color_de_la_portada_sin_imagen_es_siempre_el_mismo_para_el_mismo_curso(curso):
    assert curso.variante_de_portada == curso.pk % portadas.VARIANTES_SIN_IMAGEN
    assert curso.variante_de_portada == Curso.objects.get(pk=curso.pk).variante_de_portada


# --- la vista pública ---


def test_la_portada_de_un_curso_publicado_se_sirve_achicada_como_webp(client, curso_publicado):
    poner_portada(curso_publicado, contenido=imagen("PNG", (1600, 900)))
    respuesta = client.get(f"/cursos/{curso_publicado.slug}/portada/")
    assert respuesta.status_code == 200 and respuesta["Content-Type"] == "image/webp"
    assert abrir(respuesta.content).size == (960, 540)


def test_la_portada_se_puede_guardar_un_dia_en_el_navegador_y_no_se_adivina_su_tipo(client, curso_publicado):
    poner_portada(curso_publicado)
    respuesta = client.get(f"/cursos/{curso_publicado.slug}/portada/")
    assert "public" in respuesta["Cache-Control"] and "max-age=86400" in respuesta["Cache-Control"]
    assert respuesta["X-Content-Type-Options"] == "nosniff"


def test_un_curso_sin_portada_da_404(client, curso_publicado):
    assert client.get(f"/cursos/{curso_publicado.slug}/portada/").status_code == 404


def test_la_portada_de_un_borrador_da_404_para_todos_incluido_el_dueno(client, admin_client, curso):
    poner_portada(curso)  # `curso` es un borrador
    assert client.get(f"/cursos/{curso.slug}/portada/").status_code == 404
    assert admin_client.get(f"/cursos/{curso.slug}/portada/").status_code == 404


def test_la_portada_de_un_curso_que_no_existe_da_404(client):
    assert client.get("/cursos/no-existe/portada/").status_code == 404


def test_si_el_archivo_de_la_portada_falta_en_el_disco_da_404(client, curso_publicado):
    poner_portada(curso_publicado)
    os.remove(curso_publicado.imagen.path)
    assert client.get(f"/cursos/{curso_publicado.slug}/portada/").status_code == 404


def test_tener_una_portada_no_publica_el_resto_de_media(client, curso_publicado):
    poner_portada(curso_publicado)
    assert client.get("/media/" + curso_publicado.imagen.name).status_code == 404
    assert client.get("/media/portadas/").status_code == 404


def test_una_portada_nueva_cambia_la_direccion_para_que_el_navegador_no_muestre_la_vieja(curso_publicado):
    primera = poner_portada(curso_publicado).portada_url
    segunda = poner_portada(curso_publicado, "otra.png", imagen("PNG", (10, 10))).portada_url
    assert primera != segunda and primera.startswith(f"/cursos/{curso_publicado.slug}/portada/?v=")


def test_un_curso_sin_portada_no_tiene_direccion_de_portada(curso):
    assert curso.portada_url == ""


# --- lo que se ve en el catálogo y al compartir ---


def test_el_catalogo_muestra_la_portada_del_curso_que_la_tiene(client, curso_publicado):
    poner_portada(curso_publicado)
    html = client.get("/cursos/").content.decode()
    assert f'<img src="{curso_publicado.portada_url}" alt=""' in html
    assert "portada-vacia" not in html


def test_el_catalogo_pone_las_iniciales_sobre_el_curso_sin_portada_y_no_pide_ninguna_imagen(client, curso_publicado):
    html = client.get("/cursos/").content.decode()
    assert f'class="portada-vacia portada-{curso_publicado.variante_de_portada}"' in html
    assert "<span>PD</span>" in html and "/portada/" not in html


def test_al_compartir_un_curso_con_portada_sale_su_imagen_en_grande(client, curso_publicado):
    poner_portada(curso_publicado)
    html = client.get(curso_publicado.get_absolute_url()).content.decode()
    assert f'<meta property="og:image" content="http://testserver{curso_publicado.portada_url}">' in html
    assert '<meta name="twitter:card" content="summary_large_image">' in html


def test_al_compartir_un_curso_sin_portada_se_usa_la_tarjeta_chica(client, curso_publicado):
    html = client.get(curso_publicado.get_absolute_url()).content.decode()
    assert '<meta name="twitter:card" content="summary">' in html and "/portada/" not in html


# --- el panel ---

DATOS_DEL_CURSO = {
    "titulo": "Curso nuevo", "slug": "curso-nuevo", "resumen": "Resumen", "descripcion": "", "precio": "0", "publicado": "on",
    "modulos-TOTAL_FORMS": "0", "modulos-INITIAL_FORMS": "0", "modulos-MIN_NUM_FORMS": "0", "modulos-MAX_NUM_FORMS": "1000",
}


@pytest.mark.panel
def test_el_dueno_sube_la_portada_de_un_curso_desde_el_panel(admin_client):
    respuesta = admin_client.post("/admin/cursos/curso/add/", {**DATOS_DEL_CURSO, "imagen": SimpleUploadedFile("mia.png", imagen("PNG", (1280, 720)))})
    assert respuesta.status_code == 302
    curso = Curso.objects.get(slug="curso-nuevo")
    assert curso.imagen.name.startswith("portadas/curso-") and "mia" not in curso.imagen.name


@pytest.mark.panel
def test_el_panel_rechaza_una_portada_que_no_es_una_imagen(admin_client):
    respuesta = admin_client.post("/admin/cursos/curso/add/", {**DATOS_DEL_CURSO, "imagen": SimpleUploadedFile("mala.png", b"no soy una imagen")})
    # el campo de imagen de Django revisa primero y pone su propio mensaje; lo que importa es que no se guarda nada
    assert respuesta.status_code == 200 and "imagen válida" in respuesta.content.decode()
    assert not Curso.objects.filter(slug="curso-nuevo").exists()


@pytest.mark.panel
def test_el_panel_muestra_la_portada_actual_por_la_direccion_publica_y_no_por_media(admin_client, curso_publicado):
    poner_portada(curso_publicado)
    html = admin_client.get(f"/admin/cursos/curso/{curso_publicado.pk}/change/").content.decode()
    assert curso_publicado.portada_url in html and "/media/" not in html


@pytest.mark.panel
def test_un_instructor_cambia_la_portada_de_su_curso_pero_no_la_de_otro(client):
    Usuario = get_user_model()
    ana = Usuario.objects.create_user(username="ana-instructora", password="clave-de-prueba-123", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    suyo = Curso.objects.create(titulo="Suyo", slug="suyo", resumen="r", instructor=ana)
    ajeno = Curso.objects.create(titulo="Ajeno", slug="ajeno", resumen="r")
    client.force_login(ana)
    datos = {"titulo": "Suyo", "slug": "suyo", "resumen": "r", "descripcion": "", "modulos-TOTAL_FORMS": "0", "modulos-INITIAL_FORMS": "0", "modulos-MIN_NUM_FORMS": "0", "modulos-MAX_NUM_FORMS": "1000"}
    assert client.post(f"/admin/cursos/curso/{suyo.pk}/change/", {**datos, "imagen": SimpleUploadedFile("a.png", imagen())}).status_code == 302
    assert Curso.objects.get(pk=suyo.pk).imagen
    assert client.post(f"/admin/cursos/curso/{ajeno.pk}/change/", {**datos, "slug": "ajeno", "imagen": SimpleUploadedFile("a.png", imagen())}).status_code in (403, 404, 302)
    assert not Curso.objects.get(pk=ajeno.pk).imagen  # el curso ajeno no cambió, diga lo que diga la respuesta


# --- el nombre del sitio: de «Cursosia» a «yase» ---


def migracion():
    return importlib.import_module("paginas.migrations.0012_nombre_yase")


def test_la_migracion_cambia_el_nombre_de_siempre_por_yase():
    AjustesSitio.objects.all().delete()
    AjustesSitio.objects.create(nombre_sitio="Cursosia")
    migracion().renombrar(apps, None)
    assert AjustesSitio.objects.get().nombre_sitio == "yase"


def test_la_migracion_no_toca_un_nombre_que_el_dueno_ya_cambio():
    AjustesSitio.objects.all().delete()
    AjustesSitio.objects.create(nombre_sitio="Academia Andina")
    migracion().renombrar(apps, None)
    assert AjustesSitio.objects.get().nombre_sitio == "Academia Andina"


def test_un_sitio_nuevo_empieza_llamandose_yase():
    AjustesSitio.objects.all().delete()
    assert AjustesSitio.cargar().nombre_sitio == "yase"
