import re

from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.management import call_command

HUELLA = re.compile(r"^/static/css/estilos\.[0-9a-f]{12}\.css$")


def publicar(settings, destino, carpetas=None):
    settings.STATIC_ROOT = destino
    if carpetas is not None:
        settings.STATICFILES_DIRS = carpetas
    call_command("collectstatic", interactive=False, verbosity=0)


def test_sin_collectstatic_el_enlace_es_el_normal(settings, tmp_path):
    settings.STATIC_ROOT = tmp_path  # una carpeta vacía: todavía no se corrió collectstatic
    assert staticfiles_storage.url("css/estilos.css") == "/static/css/estilos.css"


def test_con_collectstatic_el_nombre_lleva_huella(settings, tmp_path):
    publicar(settings, tmp_path)
    enlace = staticfiles_storage.url("css/estilos.css")
    assert HUELLA.match(enlace), enlace
    assert (tmp_path / enlace.removeprefix("/static/")).exists()  # el archivo con huella existe de verdad


def test_si_el_archivo_cambia_la_huella_cambia(settings, tmp_path):
    origen = tmp_path / "origen"
    (origen / "css").mkdir(parents=True)
    estilo = origen / "css" / "prueba.css"
    estilo.write_text("body { color: black; }", encoding="utf-8")
    publicar(settings, tmp_path / "publicado_1", [origen])
    antes = staticfiles_storage.url("css/prueba.css")
    estilo.write_text("body { color: red; }", encoding="utf-8")
    publicar(settings, tmp_path / "publicado_2", [origen])
    despues = staticfiles_storage.url("css/prueba.css")
    assert antes != despues  # otro contenido, otro nombre: el navegador pide el nuevo
    assert re.match(r"^/static/css/prueba\.[0-9a-f]{12}\.css$", despues)


def test_la_fuente_sale_con_huella_y_el_css_publicado_apunta_a_esa_misma_huella(settings, tmp_path):
    """Si el CSS pidiera la fuente por su nombre sin huella, el navegador podría tener una copia vieja o dar 404."""
    publicar(settings, tmp_path)
    css = (tmp_path / staticfiles_storage.url("css/estilos.css").removeprefix("/static/")).read_text(encoding="utf-8")
    fuente = staticfiles_storage.url("fonts/plus-jakarta-sans-latin-wght-normal.woff2")
    assert re.match(r"^/static/fonts/plus-jakarta-sans-latin-wght-normal\.[0-9a-f]{12}\.woff2$", fuente), fuente
    assert (tmp_path / fuente.removeprefix("/static/")).exists()
    assert fuente.rsplit("/", 1)[1] in css  # el @font-face del CSS publicado ya trae el nombre con huella
