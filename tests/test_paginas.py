import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db


def nombres_de_plantillas(respuesta):
    return [plantilla.name for plantilla in respuesta.templates]


def test_la_pagina_de_inicio_carga(client):
    respuesta = client.get("/")
    assert respuesta.status_code == 200
    assert "paginas/inicio.html" in nombres_de_plantillas(respuesta)
    assert "Cursosia" in respuesta.content.decode()


def test_la_pagina_acerca_sembrada_por_la_migracion_carga(client):
    respuesta = client.get("/p/acerca/")
    assert respuesta.status_code == 200
    assert "paginas/pagina.html" in nombres_de_plantillas(respuesta)


def test_el_menu_enlaza_a_acerca_y_acerca_vuelve_al_inicio(client):
    assert 'href="/p/acerca/"' in client.get("/").content.decode()
    assert 'href="/"' in client.get("/p/acerca/").content.decode()


def test_los_nombres_de_las_direcciones(client):
    assert reverse("paginas:inicio") == "/"
    assert reverse("paginas:pagina", args=["acerca"]) == "/p/acerca/"
    assert reverse("paginas:preguntas") == "/preguntas/"


def test_una_direccion_que_no_existe_da_404(client):
    assert client.get("/no-existe/").status_code == 404
