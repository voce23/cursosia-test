import pytest
from django.contrib.auth import get_user_model
from django.test import Client

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
CLAVE = "una-clave-larga-y-rara-2026"
DATOS = {"username": "ana", "email": "ana@example.com", "password1": CLAVE, "password2": CLAVE, "acepto": "on"}


def crear_ana():
    return Usuario.objects.create_user(username="ana", email="ana@example.com", password=CLAVE)


def test_la_pagina_de_registro_carga_con_sus_campos(client):
    respuesta = client.get("/registro/")
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    for campo in ("username", "email", "password1", "password2"):
        assert f'name="{campo}"' in html
    assert 'name="csrfmiddlewaretoken"' in html


def test_un_registro_valido_crea_la_cuenta_y_entra_solo(client):
    respuesta = client.post("/registro/", DATOS)
    assert respuesta.status_code == 302 and respuesta["Location"] == "/"
    ana = Usuario.objects.get(username="ana")
    assert ana.email == "ana@example.com"
    assert client.session["_auth_user_id"] == str(ana.pk)
    assert "¡Bienvenido, ana!" in client.get("/").content.decode()


def test_la_contrasena_se_guarda_cifrada_y_nunca_tal_cual(client):
    client.post("/registro/", DATOS)
    ana = Usuario.objects.get(username="ana")
    assert ana.password != CLAVE
    assert ana.password.startswith("pbkdf2_sha256$")
    assert ana.check_password(CLAVE)


def test_el_menu_cambia_segun_la_sesion(client):
    anonimo = client.get("/").content.decode()
    assert "Entrar" in anonimo and "Crear cuenta" in anonimo and "Salir" not in anonimo
    client.post("/registro/", DATOS)
    con_sesion = client.get("/").content.decode()
    assert ">ana</a>" in con_sesion and "Salir" in con_sesion and "Crear cuenta" not in con_sesion


def test_las_contrasenas_distintas_se_rechazan(client):
    html = client.post("/registro/", {**DATOS, "password2": "otra-distinta-1234"}).content.decode()
    assert 'class="error"' in html
    assert Usuario.objects.count() == 0


@pytest.mark.parametrize("clave", ["corta1", "password", "1234567890", "anaquispe-2026"])
def test_una_contrasena_debil_se_rechaza(client, clave):
    # corta, muy común, solo números, y parecida al nombre de usuario
    datos = {**DATOS, "username": "anaquispe", "password1": clave, "password2": clave}
    html = client.post("/registro/", datos).content.decode()
    assert 'class="error"' in html
    assert Usuario.objects.count() == 0


def test_un_nombre_de_usuario_repetido_se_rechaza(client):
    crear_ana()
    html = client.post("/registro/", {**DATOS, "email": "otra@example.com"}).content.decode()
    assert 'class="error"' in html
    assert Usuario.objects.count() == 1


def test_un_correo_repetido_se_rechaza_aunque_cambien_las_mayusculas(client):
    crear_ana()
    html = client.post("/registro/", {**DATOS, "username": "ana2", "email": "ANA@Example.com"}).content.decode()
    assert "Ya existe una cuenta con ese correo." in html
    assert Usuario.objects.count() == 1


def test_quien_ya_tiene_sesion_no_ve_el_registro(client):
    crear_ana()
    client.login(username="ana", password=CLAVE)
    assert client.get("/registro/").status_code == 302


def test_se_puede_entrar_con_la_contrasena_correcta(client):
    crear_ana()
    respuesta = client.post("/entrar/", {"username": "ana", "password": CLAVE})
    assert respuesta.status_code == 302 and respuesta["Location"] == "/"
    assert "_auth_user_id" in client.session


def test_una_contrasena_equivocada_no_dice_si_el_usuario_existe(client):
    crear_ana()
    existente = client.post("/entrar/", {"username": "ana", "password": "equivocada-0000"})
    inexistente = client.post("/entrar/", {"username": "nadie", "password": "equivocada-0000"})
    assert "_auth_user_id" not in client.session

    def error(r):
        html = r.content.decode()
        return html[html.index('class="error"'):].split("</p>")[0]

    assert existente.status_code == inexistente.status_code == 200
    assert error(existente) == error(inexistente)  # el mismo mensaje en los dos casos


def test_despues_de_entrar_vuelve_a_la_pagina_pedida_pero_nunca_a_otro_sitio(client):
    crear_ana()
    ok = client.post("/entrar/?next=/cuenta/", {"username": "ana", "password": CLAVE, "next": "/cuenta/"})
    assert ok["Location"] == "/cuenta/"
    client.post("/salir/")
    ajeno = client.post("/entrar/", {"username": "ana", "password": CLAVE, "next": "https://sitio-malo.example/"})
    assert ajeno["Location"] == "/"


def test_salir_es_un_post_y_cierra_la_sesion(client):
    crear_ana()
    client.login(username="ana", password=CLAVE)
    assert client.get("/salir/").status_code == 405  # un enlace cualquiera no puede cerrar tu sesión
    respuesta = client.post("/salir/")
    assert respuesta.status_code == 302 and respuesta["Location"] == "/"
    assert "_auth_user_id" not in client.session


def test_mi_cuenta_pide_iniciar_sesion(client):
    respuesta = client.get("/cuenta/")
    assert respuesta.status_code == 302 and respuesta["Location"] == "/entrar/?next=/cuenta/"
    crear_ana()
    client.login(username="ana", password=CLAVE)
    html = client.get("/cuenta/").content.decode()
    assert "ana@example.com" in html and "<strong>ana</strong>" in html


def test_sin_el_token_csrf_no_se_puede_entrar():
    crear_ana()
    respuesta = Client(enforce_csrf_checks=True).post("/entrar/", {"username": "ana", "password": CLAVE})
    assert respuesta.status_code == 403
