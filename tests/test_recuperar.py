"""Recuperar la contraseña por correo (etapa 47): el pedido del enlace, el correo, el cambio y lo que NO debe revelar ni guardar."""
import re
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.urls import reverse

from cuentas.views import _validez
from paginas.models import AjustesSitio, CorreoSaliente

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
CLAVE_VIEJA = "clave-vieja-de-prueba-123"
CLAVE_NUEVA = "una-clave-nueva-muy-larga-9876"


@pytest.fixture
def ana(db):
    return Usuario.objects.create_user(username="ana", email="ana@ejemplo.com", password=CLAVE_VIEJA)


def pedir_enlace(client, correo="ana@ejemplo.com", **extra):
    return client.post(reverse("cuentas:recuperar"), {"email": correo}, **extra)


def enlace_del_correo(mailoutbox):
    return re.search(r"https?://\S+/recuperar/\S+/\S+/", mailoutbox[0].body).group(0)


def ruta_del(enlace):
    return "/" + enlace.split("/", 3)[3]


def cambiar(client, ruta, uno=CLAVE_NUEVA, dos=CLAVE_NUEVA):
    """Abre el enlace del correo (Django lo redirige a una dirección sin el código) y manda la contraseña nueva."""
    destino = client.get(ruta).url
    return client.post(destino, {"new_password1": uno, "new_password2": dos})


# --- la entrada ---


def test_la_pagina_de_entrar_ofrece_recuperar_la_contrasena(client):
    assert reverse("cuentas:recuperar") in client.get(reverse("cuentas:entrar")).content.decode()


def test_la_pagina_para_pedir_el_enlace_tiene_su_formulario(client, formulario_de):
    html = client.get(reverse("cuentas:recuperar")).content.decode()
    formulario = formulario_de(html, reverse("cuentas:recuperar"))
    assert "csrfmiddlewaretoken" in formulario and 'name="email"' in formulario


@pytest.mark.parametrize("nombre", ["recuperar", "recuperar_enviado", "recuperar_listo"])
def test_las_paginas_de_recuperar_no_se_indexan(client, nombre):
    respuesta = client.get(reverse(f"cuentas:{nombre}"))
    assert respuesta.status_code == 200 and respuesta["X-Robots-Tag"] == "noindex, nofollow" and 'name="robots" content="noindex' in respuesta.content.decode()


def test_robots_pide_no_recorrer_la_recuperacion(client):
    assert "Disallow: /recuperar/" in client.get("/robots.txt").content.decode().splitlines()


# --- el correo ---


def test_pedir_el_enlace_manda_un_correo_a_esa_persona_y_lleva_a_revisa_tu_correo(client, ana, mailoutbox):
    respuesta = pedir_enlace(client)
    assert respuesta.status_code == 302 and respuesta["Location"] == reverse("cuentas:recuperar_enviado")
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ["ana@ejemplo.com"]


def test_el_asunto_y_el_texto_estan_en_espanol_con_el_nombre_del_sitio(client, ana, mailoutbox):
    pedir_enlace(client)
    assert mailoutbox[0].subject == "Recupera tu contraseña de Cursosia"
    assert "Hola ana" in mailoutbox[0].body and "Si no fuiste tú, ignora este correo" in mailoutbox[0].body


def test_el_correo_dice_cuanto_dura_el_enlace(client, ana, mailoutbox):
    pedir_enlace(client)
    assert "vale 1 hora" in mailoutbox[0].body


def test_el_correo_lleva_la_firma_del_sitio(client, ana, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.firma_correos = "El equipo de Cursosia"
    ajustes.save()
    pedir_enlace(client)
    assert mailoutbox[0].body.rstrip().endswith("El equipo de Cursosia")


def test_el_enlace_apunta_a_este_sitio_con_https_si_el_pedido_llego_por_https(client, ana, mailoutbox):
    pedir_enlace(client, secure=True)
    assert enlace_del_correo(mailoutbox).startswith("https://testserver/recuperar/")


def test_un_nombre_de_sitio_con_caracteres_especiales_no_se_escapa_en_el_texto(client, ana, mailoutbox):
    AjustesSitio.cargar()
    AjustesSitio.objects.filter(pk=1).update(nombre_sitio="Tom & Jerry <cursos>")
    pedir_enlace(client)
    assert "Tom & Jerry <cursos>" in mailoutbox[0].body and "&amp;" not in mailoutbox[0].body


def test_un_nombre_de_sitio_con_saltos_de_linea_no_rompe_el_asunto(client, ana, mailoutbox):
    AjustesSitio.cargar()
    AjustesSitio.objects.filter(pk=1).update(nombre_sitio="Cursosia\r\nBcc: robo@ejemplo.com")
    pedir_enlace(client)
    assert "\n" not in mailoutbox[0].subject and mailoutbox[0].bcc == []


def test_el_correo_sale_con_el_nombre_del_sitio_y_la_direccion_configurada(client, ana, mailoutbox, settings):
    pedir_enlace(client)
    assert mailoutbox[0].from_email == f"Cursosia <{settings.DEFAULT_FROM_EMAIL}>"


# --- lo que NO revela ---


def test_un_correo_sin_cuenta_recibe_la_misma_respuesta_y_no_se_manda_nada(client, ana, mailoutbox):
    con_cuenta = pedir_enlace(client)
    mailoutbox.clear()
    sin_cuenta = pedir_enlace(client, "nadie@ejemplo.com")
    assert (sin_cuenta.status_code, sin_cuenta["Location"]) == (con_cuenta.status_code, con_cuenta["Location"]) and mailoutbox == []


def test_una_cuenta_desactivada_no_recibe_el_enlace(client, ana, mailoutbox):
    ana.is_active = False
    ana.save()
    respuesta = pedir_enlace(client)
    assert respuesta["Location"] == reverse("cuentas:recuperar_enviado") and mailoutbox == []


def test_la_pagina_de_revisa_tu_correo_no_dice_si_la_cuenta_existe(client):
    html = client.get(reverse("cuentas:recuperar_enviado")).content.decode()
    assert "Si hay una cuenta con ese correo" in html


def test_el_correo_de_recuperacion_no_se_guarda_en_la_base(client, ana, mailoutbox):
    pedir_enlace(client)
    assert CorreoSaliente.objects.count() == 0  # llevaría un enlace secreto


def test_un_pedido_con_otro_host_se_rechaza_y_no_manda_nada(client, ana, mailoutbox):
    respuesta = pedir_enlace(client, headers={"Host": "malo.ejemplo.net"})
    assert respuesta.status_code == 400 and mailoutbox == []


# --- cambiar la contraseña ---


def test_con_el_enlace_del_correo_la_persona_elige_una_contrasena_nueva_y_entra_con_ella(client, ana, mailoutbox):
    pedir_enlace(client)
    respuesta = cambiar(client, ruta_del(enlace_del_correo(mailoutbox)))
    ana.refresh_from_db()
    assert respuesta.status_code == 302 and respuesta["Location"] == reverse("cuentas:recuperar_listo")
    assert ana.check_password(CLAVE_NUEVA) and not ana.check_password(CLAVE_VIEJA)
    assert client.login(username="ana", password=CLAVE_NUEVA)


def test_el_enlace_esconde_su_codigo_en_la_direccion_antes_de_mostrar_el_formulario(client, ana, mailoutbox):
    pedir_enlace(client)
    ruta = ruta_del(enlace_del_correo(mailoutbox))
    destino = client.get(ruta).url
    assert destino.endswith("/recuperar/" + ruta.split("/")[2] + "/set-password/") or "set-password" in destino


def test_el_formulario_de_la_contrasena_nueva_se_ve_y_muestra_las_reglas(client, ana, mailoutbox):
    pedir_enlace(client)
    html = client.get(client.get(ruta_del(enlace_del_correo(mailoutbox))).url).content.decode()
    assert "Elige tu contraseña nueva" in html and 'name="new_password1"' in html and "al menos 8 caracteres" in html


def test_el_enlace_sirve_una_sola_vez(client, ana, mailoutbox):
    pedir_enlace(client)
    ruta = ruta_del(enlace_del_correo(mailoutbox))
    cambiar(client, ruta)
    segundo = client.get(ruta, follow=True)
    assert "Este enlace ya no sirve" in segundo.content.decode()


def test_un_enlace_adulterado_no_sirve(client, ana, mailoutbox):
    pedir_enlace(client)
    ruta = ruta_del(enlace_del_correo(mailoutbox))
    uid, token = ruta.split("/")[2], ruta.split("/")[3]
    html = client.get(f"/recuperar/{uid}/{token[:-3]}abc/").content.decode()
    assert "Este enlace ya no sirve" in html


def test_el_enlace_vale_hasta_una_hora_y_despues_ya_no(client, ana, mailoutbox):
    pedir_enlace(client)
    ruta = ruta_del(enlace_del_correo(mailoutbox))
    ahora = datetime.now()
    with patch.object(PasswordResetTokenGenerator, "_now", return_value=ahora + timedelta(minutes=59)):
        assert "Este enlace ya no sirve" not in client.get(ruta, follow=True).content.decode()
    with patch.object(PasswordResetTokenGenerator, "_now", return_value=ahora + timedelta(minutes=61)):
        assert "Este enlace ya no sirve" in client.get(ruta, follow=True).content.decode()


def test_una_contrasena_debil_no_se_acepta_y_la_vieja_sigue(client, ana, mailoutbox):
    pedir_enlace(client)
    respuesta = cambiar(client, ruta_del(enlace_del_correo(mailoutbox)), "12345678", "12345678")
    ana.refresh_from_db()
    assert respuesta.status_code == 200 and ana.check_password(CLAVE_VIEJA)


def test_dos_contrasenas_distintas_no_se_aceptan(client, ana, mailoutbox):
    pedir_enlace(client)
    respuesta = cambiar(client, ruta_del(enlace_del_correo(mailoutbox)), CLAVE_NUEVA, CLAVE_NUEVA + "x")
    ana.refresh_from_db()
    assert respuesta.status_code == 200 and ana.check_password(CLAVE_VIEJA)


def test_la_pagina_de_contrasena_cambiada_ofrece_entrar(client):
    assert reverse("cuentas:entrar") in client.get(reverse("cuentas:recuperar_listo")).content.decode()


def test_el_enlace_de_otra_persona_no_cambia_la_contrasena_de_ana(client, ana, mailoutbox):
    beto = Usuario.objects.create_user(username="beto", email="beto@ejemplo.com", password=CLAVE_VIEJA)
    pedir_enlace(client, "beto@ejemplo.com")
    cambiar(client, ruta_del(enlace_del_correo(mailoutbox)))
    ana.refresh_from_db()
    beto.refresh_from_db()
    assert ana.check_password(CLAVE_VIEJA) and beto.check_password(CLAVE_NUEVA)


# --- cuánto dura, dicho para una persona ---


@pytest.mark.parametrize("segundos,texto", [(3600, "1 hora"), (7200, "2 horas"), (1800, "30 minutos"), (60, "1 minuto"), (90, "2 minutos"), (10, "1 minuto")])
def test_la_duracion_del_enlace_se_dice_en_palabras(settings, segundos, texto):
    settings.PASSWORD_RESET_TIMEOUT = segundos
    assert _validez() == texto


def test_la_pagina_de_elegir_la_contrasena_tampoco_se_indexa(client, ana, mailoutbox):
    pedir_enlace(client)
    respuesta = client.get(client.get(ruta_del(enlace_del_correo(mailoutbox))).url)
    assert respuesta["X-Robots-Tag"] == "noindex, nofollow" and 'name="robots" content="noindex' in respuesta.content.decode()
