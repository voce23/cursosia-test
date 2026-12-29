"""Páginas de error propias y registro de errores (etapa 44: lo que pasa con DEBUG=False)."""
import io
import logging
import re
from unittest import mock

import pytest
from django.test import Client, RequestFactory
from django.views.defaults import server_error

def solo_un(html, patron):
    return len(re.findall(patron, html)) == 1


@pytest.fixture
def sin_errores_visibles(client):
    """Que el cliente de pruebas devuelva la respuesta 500 en vez de relanzar el error, como lo haría un navegador."""
    client.raise_request_exception = False
    return client


@pytest.fixture
def falla_el_inicio():
    """Hace que la página de inicio levante un error inesperado."""
    with mock.patch("paginas.views.render", side_effect=RuntimeError("falla de prueba del inicio")):
        yield


@pytest.fixture
def registro():
    """Lo que el logger «django» escribe a su salida de errores, capturado en memoria (se restaura al terminar)."""
    controlador = logging.getLogger("django").handlers[0]
    captura = io.StringIO()
    anterior = controlador.setStream(captura)
    yield captura
    controlador.setStream(anterior)


# ---------- 404 ----------

@pytest.mark.django_db
def test_una_direccion_que_no_existe_da_404_con_el_diseno_del_sitio(client):
    respuesta = client.get("/esta-pagina-no-existe/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 404
    assert "No encontramos esa página" in html
    assert 'class="menu"' in html  # tiene el menú: la persona no queda en un callejón sin salida
    assert "Not Found" not in html and "The requested resource" not in html


@pytest.mark.django_db
def test_el_404_ofrece_volver_al_inicio_y_al_catalogo(client):
    html = client.get("/esta-pagina-no-existe/").content.decode()
    contenido = html.split('id="contenido"', 1)[1].split("</main>", 1)[0]  # solo la página: el menú de arriba ya trae un enlace al inicio
    assert '<a class="boton" href="/">Ir al inicio</a>' in contenido
    assert '<a class="boton secundario" href="/cursos/">Ver los cursos</a>' in contenido
    assert solo_un(html, r"<h1[\s>]")


@pytest.mark.django_db
def test_el_404_no_repite_lo_que_vino_en_la_direccion(client):
    html = client.get("/<script>alert(1)</script>/").content.decode()
    assert "<script>alert(1)" not in html and "alert(1)" not in html


@pytest.mark.django_db
def test_un_curso_o_una_pagina_inexistente_dan_el_mismo_404_amable(client):
    for ruta in ("/cursos/no-existe/", "/p/no-existe/"):
        respuesta = client.get(ruta)
        assert respuesta.status_code == 404 and "No encontramos esa página" in respuesta.content.decode()


@pytest.mark.django_db
def test_un_404_no_se_escribe_en_el_registro_de_errores(client, registro):
    client.get("/wp-login.php")
    assert registro.getvalue() == ""  # los robots piden mil direcciones que no existen: no llenan el registro


# ---------- 403 ----------

@pytest.mark.django_db
def test_sin_permiso_se_muestra_la_pagina_403_propia(admin_client):
    respuesta = admin_client.get("/admin/paginas/ajustessitio/add/")  # los ajustes no se agregan: ni el dueño puede
    assert respuesta.status_code == 403
    html = respuesta.content.decode()
    assert "No tienes permiso para ver esto" in html and "403 Forbidden" not in html


@pytest.mark.django_db
def test_la_403_invita_a_iniciar_sesion_solo_a_quien_no_la_inicio(client, admin_client):
    visible = admin_client.get("/admin/paginas/ajustessitio/add/").content.decode()
    assert "Iniciar sesión" not in visible  # el dueño ya la inició


@pytest.mark.django_db
def test_un_formulario_sin_token_csrf_da_una_403_amable_y_sin_el_motivo_tecnico():
    cliente = Client(enforce_csrf_checks=True)
    respuesta = cliente.post("/contacto/", {"nombre": "x", "correo": "x@x.com", "mensaje": "hola"})
    html = respuesta.content.decode()
    assert respuesta.status_code == 403
    assert "No pudimos enviar el formulario" in html
    assert "CSRF" not in html and "token" not in html.lower() and "Forbidden" not in html  # el detalle técnico no le sirve a quien navega


# ---------- Host no permitido (la razón de que NO exista 400.html) ----------

@pytest.mark.django_db
def test_un_host_no_permitido_da_400_y_no_un_500(client):
    # Django dibuja 400.html CON el pedido (y con mis procesadores de contexto, que leen el host): por eso no hay 400.html
    respuesta = client.get("/", HTTP_HOST="sitio-que-no-esta-permitido.example")
    assert respuesta.status_code == 400
    assert "sitio-que-no-esta-permitido" not in respuesta.content.decode()


# ---------- 500 ----------

@pytest.mark.django_db
def test_un_error_inesperado_da_la_pagina_500_propia(sin_errores_visibles, falla_el_inicio):
    respuesta = sin_errores_visibles.get("/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 500
    assert "Algo falló de nuestro lado" in html
    assert "Server Error (500)" not in html and "falla de prueba" not in html  # el error técnico no sale en pantalla


def test_la_500_se_dibuja_sin_pedido_sin_base_de_datos_y_sin_archivos_estaticos():
    # sin la fixture «db»: cualquier consulta a la base fallaría. La 500 puede ocurrir justo cuando la base se cae.
    respuesta = server_error(RequestFactory().get("/"))
    html = respuesta.content.decode()
    assert respuesta.status_code == 500
    assert "Algo falló de nuestro lado" in html and '<html lang="es">' in html
    assert 'rel="stylesheet"' not in html and "/static/" not in html  # el estilo va dentro de la página
    assert "{{" not in html and "{%" not in html  # nada quedó sin resolver
    assert 'href="/"' in html  # y ofrece una salida


def test_la_500_pide_no_ser_guardada_por_los_buscadores():
    assert 'name="robots" content="noindex, nofollow"' in server_error(RequestFactory().get("/")).content.decode()


# ---------- el registro de errores ----------

def test_el_logger_de_django_escribe_a_la_salida_de_errores_aunque_DEBUG_este_apagado(settings):
    assert settings.DEBUG is False
    controladores = logging.getLogger("django").handlers
    assert len(controladores) == 1 and isinstance(controladores[0], logging.StreamHandler)
    assert not controladores[0].filters  # sin el filtro «solo con DEBUG» que traía Django: este escribe siempre


@pytest.mark.django_db
def test_un_error_500_deja_su_traceback_en_el_registro(sin_errores_visibles, falla_el_inicio, registro):
    sin_errores_visibles.get("/")
    texto = registro.getvalue()
    assert "ERROR django.request: Internal Server Error: /" in texto
    assert "RuntimeError: falla de prueba del inicio" in texto  # el traceback con el mensaje del error
    assert "Traceback (most recent call last)" in texto


@pytest.mark.django_db
def test_un_host_no_permitido_no_llena_el_registro_con_un_traceback(client, registro):
    client.get("/", HTTP_HOST="robot.example")
    assert registro.getvalue() == ""  # sin esto, cada robot que escanea el servidor dejaría una página de traceback


def test_el_logger_solo_registra_errores_y_no_cada_aviso(settings):
    assert logging.getLogger("django").level == logging.ERROR


# ---------- conexiones a la base ----------

def test_las_conexiones_persistentes_son_una_opcion_del_env_y_en_tu_computadora_estan_apagadas(settings):
    base = settings.DATABASES["default"]
    assert base["CONN_MAX_AGE"] == 0 and base["CONN_HEALTH_CHECKS"] is False  # el servidor las enciende en ajustes_servidor.py
