import pytest
from django.test import Client

from paginas.models import MensajeContacto

pytestmark = pytest.mark.django_db

DATOS = {"nombre": "Ana Quispe", "correo": "ana@example.com", "mensaje": "Hola, quisiera saber cuándo abren las inscripciones."}


def test_la_pagina_de_contacto_carga_con_su_formulario(client):
    respuesta = client.get("/contacto/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "<title>Contacto · Cursosia</title>" in html
    for campo in ("nombre", "correo", "mensaje"):
        assert f'name="{campo}"' in html
    assert 'name="csrfmiddlewaretoken"' in html
    assert 'method="post"' in html


def test_el_menu_tiene_el_enlace_a_contacto(client):
    assert 'href="/contacto/"' in client.get("/").content.decode()


def test_un_mensaje_valido_se_guarda_y_se_agradece_una_sola_vez(client):
    respuesta = client.post("/contacto/", DATOS)
    assert respuesta.status_code == 302
    assert respuesta["Location"] == "/contacto/"
    assert MensajeContacto.objects.count() == 1
    assert "¡Gracias! Recibimos tu mensaje." in client.get("/contacto/").content.decode()
    assert "¡Gracias!" not in client.get("/contacto/").content.decode()


def test_el_mensaje_se_guarda_sin_espacios_de_mas(client):
    client.post("/contacto/", {**DATOS, "mensaje": "   Hola, quiero más información   "})
    assert MensajeContacto.objects.get().mensaje == "Hola, quiero más información"


def test_un_correo_mal_escrito_muestra_el_error_y_no_guarda(client):
    respuesta = client.post("/contacto/", {**DATOS, "correo": "ana-arroba-example"})
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert 'class="error"' in html
    assert MensajeContacto.objects.count() == 0
    assert 'value="Ana Quispe"' in html  # lo que ya escribió se conserva


def test_un_mensaje_muy_corto_se_rechaza(client):
    html = client.post("/contacto/", {**DATOS, "mensaje": "Hola"}).content.decode()
    assert "Escribe un mensaje un poco más largo" in html
    assert MensajeContacto.objects.count() == 0


def test_los_campos_vacios_dicen_que_son_obligatorios(client):
    html = client.post("/contacto/", {"nombre": "", "correo": "", "mensaje": ""}).content.decode()
    assert html.count("Este campo es obligatorio.") == 3
    assert MensajeContacto.objects.count() == 0


def test_un_nombre_demasiado_largo_se_rechaza(client):
    html = client.post("/contacto/", {**DATOS, "nombre": "A" * 81}).content.decode()
    assert "80" in html and 'class="error"' in html
    assert MensajeContacto.objects.count() == 0


def test_sin_el_token_csrf_el_envio_se_rechaza():
    cliente = Client(enforce_csrf_checks=True)
    respuesta = cliente.post("/contacto/", DATOS)
    assert respuesta.status_code == 403
    assert MensajeContacto.objects.count() == 0


def test_el_html_que_escribe_la_gente_se_muestra_como_texto(client, admin_client):
    client.post("/contacto/", {**DATOS, "nombre": "<script>alert(1)</script>"})
    html = admin_client.get("/admin/paginas/mensajecontacto/").content.decode()
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>alert(1)</script>" not in html
    mal = client.post("/contacto/", {"nombre": "<b>x</b>", "correo": "no", "mensaje": "corto"}).content.decode()
    assert "&lt;b&gt;x&lt;/b&gt;" in mal


def test_los_mensajes_se_listan_del_mas_nuevo_al_mas_viejo():
    primero = MensajeContacto.objects.create(nombre="Uno", correo="a@example.com", mensaje="El primer mensaje")
    segundo = MensajeContacto.objects.create(nombre="Dos", correo="b@example.com", mensaje="El segundo mensaje")
    assert list(MensajeContacto.objects.all()) == [segundo, primero]
    assert str(segundo) == "Dos: El segundo mensaje"


def test_el_panel_lista_los_mensajes_y_permite_marcarlos_como_leidos(admin_client):
    mensaje = MensajeContacto.objects.create(nombre="Ana", correo="ana@example.com", mensaje="Hola, tengo una pregunta")
    assert "Ana" in admin_client.get("/admin/paginas/mensajecontacto/").content.decode()
    respuesta = admin_client.post(f"/admin/paginas/mensajecontacto/{mensaje.pk}/change/", {"leido": "on"})
    assert respuesta.status_code == 302
    mensaje.refresh_from_db()
    assert mensaje.leido is True
    assert mensaje.nombre == "Ana"  # los demás campos no se pueden cambiar desde el panel


def test_el_panel_no_deja_escribir_mensajes_a_mano(admin_client):
    assert admin_client.get("/admin/paginas/mensajecontacto/add/").status_code == 403
