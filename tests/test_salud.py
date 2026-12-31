"""/salud/ (etapa 55; docs/MONITOREO.md): el «¿estás vivo?» para un monitor externo. Sin sesión, sin datos, nunca en caché."""
import json

import pytest
from django.db import connection

pytestmark = pytest.mark.django_db


def test_responde_200_y_dice_que_esta_ok(client):
    respuesta = client.get("/salud/")
    assert respuesta.status_code == 200
    assert json.loads(respuesta.content) == {"estado": "ok"}
    assert respuesta["Content-Type"] == "application/json"


def test_un_monitor_que_pide_solo_la_cabecera_tambien_recibe_200(client):
    assert client.head("/salud/").status_code == 200


@pytest.mark.parametrize("metodo", ["post", "put", "delete", "patch"])
def test_solo_se_puede_consultar_no_enviar(client, metodo):
    assert getattr(client, metodo)("/salud/").status_code == 405


def test_no_pide_sesion_ni_inicio_de_sesion(client):
    respuesta = client.get("/salud/")
    assert respuesta.status_code == 200 and "Location" not in respuesta


def test_nunca_se_guarda_en_cache(client):
    cabecera = client.get("/salud/")["Cache-Control"]
    assert "no-cache" in cabecera and "no-store" in cabecera and "max-age=0" in cabecera


def test_pide_a_los_buscadores_que_no_la_guarden(client):
    assert client.get("/salud/")["X-Robots-Tag"] == "noindex, nofollow"


def test_si_la_base_de_datos_falla_responde_503_y_dice_falla(client, monkeypatch):
    def fallar(*args, **kwargs):
        raise RuntimeError("la base se cayó")
    monkeypatch.setattr(connection, "cursor", fallar)
    respuesta = client.get("/salud/")
    assert respuesta.status_code == 503 and json.loads(respuesta.content) == {"estado": "falla"}


def test_la_falla_no_cuenta_nada_de_lo_que_paso(client, monkeypatch):
    def fallar(*args, **kwargs):
        raise RuntimeError("secreto-de-la-conexion-postgres://usuario@servidor")
    monkeypatch.setattr(connection, "cursor", fallar)
    cuerpo = client.get("/salud/").content.decode()
    assert "secreto" not in cuerpo and "postgres" not in cuerpo and "RuntimeError" not in cuerpo


def test_el_cuerpo_de_ok_no_dice_nada_mas(client):
    assert client.get("/salud/").content == b'{"estado": "ok"}'


def test_hace_una_sola_consulta_a_la_base(client, django_assert_num_queries):
    with django_assert_num_queries(1):
        client.get("/salud/")


def test_no_esta_en_el_mapa_del_sitio(client):
    assert "/salud/" not in client.get("/sitemap.xml").content.decode()


def test_robots_no_la_recorre(client):
    assert "Disallow: /salud/" in client.get("/robots.txt").content.decode()


def test_trae_la_politica_de_contenido_como_el_resto(client):
    assert "script-src 'self'" in client.get("/salud/")["Content-Security-Policy"]
