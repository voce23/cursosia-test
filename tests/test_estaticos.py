import pytest
from django.contrib.staticfiles import finders
from django.templatetags.static import static

pytestmark = pytest.mark.django_db


def nombres_de_plantillas(respuesta):
    return [plantilla.name for plantilla in respuesta.templates]


def test_la_direccion_de_un_archivo_estatico():
    assert static("css/estilos.css") == "/static/css/estilos.css"


def test_django_encuentra_los_archivos_de_la_carpeta_static():
    assert finders.find("css/estilos.css") is not None
    assert finders.find("img/logo.svg") is not None


def test_las_dos_paginas_usan_la_plantilla_base(client):
    for direccion in ["/", "/p/acerca/"]:
        respuesta = client.get(direccion)
        assert "base.html" in nombres_de_plantillas(respuesta)


def test_las_paginas_enlazan_la_hoja_de_estilos_y_el_logo(client):
    for direccion in ["/", "/p/acerca/"]:
        html = client.get(direccion).content.decode()
        assert 'href="/static/css/estilos.css"' in html
        assert 'src="/static/img/logo.svg"' in html


def test_el_menu_y_el_pie_estan_en_las_dos_paginas(client):
    for direccion in ["/", "/p/acerca/"]:
        html = client.get(direccion).content.decode()
        assert 'class="menu"' in html
        assert 'class="pie"' in html


def test_cada_pagina_pone_su_propio_titulo(client):
    assert "<title>Cursosia</title>" in client.get("/").content.decode()
    assert "<title>Acerca de · Cursosia</title>" in client.get("/p/acerca/").content.decode()
