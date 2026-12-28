import pytest
from django.contrib.auth import get_user_model


def test_el_usuario_es_el_propio(settings):
    assert settings.AUTH_USER_MODEL == "cuentas.Usuario"
    assert get_user_model().__name__ == "Usuario"


@pytest.mark.django_db
def test_se_puede_crear_un_usuario():
    Usuario = get_user_model()
    ana = Usuario.objects.create_user(username="ana", password="clave-de-prueba-123")
    assert Usuario.objects.count() == 1
    assert ana.check_password("clave-de-prueba-123")


def test_la_pagina_de_acceso_del_panel_carga(client, db):  # lee el nombre del sitio, por eso pide la base
    respuesta = client.get("/admin/login/")
    assert respuesta.status_code == 200
