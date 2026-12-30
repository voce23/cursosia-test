"""Los correos del sitio (etapa 47): la configuración, los avisos de pagos y de contacto, el registro de envíos y los reintentos."""
import json
import os
import smtplib
import subprocess
import sys
from pathlib import Path

import pytest
from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.core.mail.backends.base import BaseEmailBackend
from django.test import RequestFactory
from django.urls import reverse

from cursos import pagos
from cursos.models import Inscripcion, Pedido
from cursos.pagos import aprobar, rechazar, subir_comprobante
from cursos.roles import GRUPO_INSTRUCTOR
from paginas import correos
from paginas.admin import CorreoSalienteAdmin
from paginas.models import AjustesSitio, CorreoSaliente, MensajeContacto

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
RAIZ = Path(__file__).resolve().parent.parent


# --- la configuración (se lee settings.py de verdad, en un proceso aparte: se calcula al importarlo) ---


def ajustes_con(nombres, **entorno):
    """Los valores de `settings` tal como quedan con estas variables de entorno. Pone las de correo a propósito para no depender del .env de cada computadora."""
    base = {"EMAIL_HOST": "", "EMAIL_USE_SSL": "False", "EMAIL_USE_TLS": "", "EMAIL_TIMEOUT": "10"}
    entorno = {**os.environ, **base, **entorno}
    entorno = {k: v for k, v in entorno.items() if not (k in ("EMAIL_USE_TLS",) and v == "")}  # sin definir: que mande el valor por defecto
    codigo = "import json, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); from django.conf import settings; print(json.dumps({n: getattr(settings, n) for n in %r}))" % (nombres,)
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env=entorno, capture_output=True, text=True)
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def test_sin_servidor_de_correo_los_correos_salen_en_la_terminal():
    assert ajustes_con(["EMAIL_BACKEND"])["EMAIL_BACKEND"] == "django.core.mail.backends.console.EmailBackend"


def test_con_servidor_de_correo_se_envia_de_verdad_por_smtp():
    assert ajustes_con(["EMAIL_BACKEND"], EMAIL_HOST="smtp.ejemplo.com")["EMAIL_BACKEND"] == "django.core.mail.backends.smtp.EmailBackend"


def test_el_servidor_la_puerta_el_usuario_y_el_remitente_salen_del_entorno():
    valores = ajustes_con(
        ["EMAIL_HOST", "EMAIL_PORT", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "DEFAULT_FROM_EMAIL"],
        EMAIL_HOST="smtp.ejemplo.com", EMAIL_PORT="2525", EMAIL_HOST_USER="usuario", EMAIL_HOST_PASSWORD="clave", DEFAULT_FROM_EMAIL="avisos@ejemplo.com",
    )
    assert valores == {"EMAIL_HOST": "smtp.ejemplo.com", "EMAIL_PORT": 2525, "EMAIL_HOST_USER": "usuario", "EMAIL_HOST_PASSWORD": "clave", "DEFAULT_FROM_EMAIL": "avisos@ejemplo.com"}


def test_por_defecto_la_puerta_es_la_587_con_tls():
    valores = ajustes_con(["EMAIL_PORT", "EMAIL_USE_TLS", "EMAIL_USE_SSL"], EMAIL_HOST="smtp.ejemplo.com")
    assert valores == {"EMAIL_PORT": 587, "EMAIL_USE_TLS": True, "EMAIL_USE_SSL": False}


def test_con_ssl_el_tls_se_apaga_porque_django_no_admite_los_dos():
    valores = ajustes_con(["EMAIL_USE_TLS", "EMAIL_USE_SSL"], EMAIL_HOST="smtp.ejemplo.com", EMAIL_USE_SSL="True")
    assert valores == {"EMAIL_USE_TLS": False, "EMAIL_USE_SSL": True}


def test_el_servidor_de_correo_tiene_un_limite_de_espera():
    assert ajustes_con(["EMAIL_TIMEOUT"])["EMAIL_TIMEOUT"] == 10  # Django, por defecto, espera sin límite


def test_el_enlace_de_recuperar_contrasena_vale_una_hora():
    assert ajustes_con(["PASSWORD_RESET_TIMEOUT"])["PASSWORD_RESET_TIMEOUT"] == 3600


def test_el_molde_del_entorno_lista_todas_las_variables_de_correo():
    molde = (RAIZ / ".env.example").read_text()
    for variable in ("EMAIL_HOST", "EMAIL_PORT", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "EMAIL_USE_TLS", "EMAIL_USE_SSL", "EMAIL_TIMEOUT", "DEFAULT_FROM_EMAIL"):
        assert f"\n{variable}=" in "\n" + molde, variable


def test_el_molde_no_trae_ninguna_clave_de_verdad():
    linea = next(l for l in (RAIZ / ".env.example").read_text().splitlines() if l.startswith("EMAIL_HOST_PASSWORD="))
    assert linea == "EMAIL_HOST_PASSWORD="


# --- datos de prueba ---


@pytest.fixture
def dueno(db):
    return Usuario.objects.create_superuser(username="duena", password="clave-de-prueba-123", email="duena@ejemplo.com")


@pytest.fixture
def alumna(alumno):
    """`alumno` de siempre, pero con correo (sin él no se le puede avisar)."""
    alumno.email = "ana@ejemplo.com"
    alumno.save()
    return alumno


@pytest.fixture
def con_comprobante(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        resultado = subir_comprobante(pedido.pk, subida_png(), base="https://lms.ejemplo.com")
    return resultado


@pytest.fixture
def con_contacto():
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto = "contacto@ejemplo.com"
    ajustes.save()
    return ajustes


def a_quien(buzon):
    return sorted(c.to[0] for c in buzon)


# --- avisar al subir el comprobante ---


def test_al_subir_el_comprobante_el_alumno_recibe_un_aviso_con_su_pedido(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png(), base="https://lms.ejemplo.com")
    mensaje = next(m for m in mailoutbox if m.to == ["ana@ejemplo.com"])
    assert pedido.referencia in mensaje.subject and "Python desde cero" in mensaje.body and "(49,00 Bs)" in mensaje.body
    assert f"https://lms.ejemplo.com{pedido.get_absolute_url()}" in mensaje.body


def test_al_subir_el_comprobante_el_dueno_recibe_el_aviso_con_el_enlace_al_panel(con_comprobante, dueno, mailoutbox):
    mensaje = next(m for m in mailoutbox if m.to == ["duena@ejemplo.com"])
    assert con_comprobante.referencia in mensaje.subject and "ana" in mensaje.subject and "49,00 Bs" in mensaje.body
    assert f"https://lms.ejemplo.com{reverse('admin:cursos_pedido_change', args=[con_comprobante.pk])}" in mensaje.body


def test_los_avisos_del_dueno_van_al_correo_de_contacto_si_esta(pedido, alumna, dueno, con_contacto, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert a_quien(mailoutbox) == ["ana@ejemplo.com", "contacto@ejemplo.com"]


def test_sin_correo_de_contacto_los_avisos_van_a_los_superusuarios_activos(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    otro = Usuario.objects.create_superuser(username="otro", password="clave-de-prueba-123", email="otro@ejemplo.com")
    Usuario.objects.create_superuser(username="inactivo", password="clave-de-prueba-123", email="inactivo@ejemplo.com", is_active=False)
    Usuario.objects.create_superuser(username="sincorreo", password="clave-de-prueba-123", email="")
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert a_quien(mailoutbox) == ["ana@ejemplo.com", "duena@ejemplo.com", "otro@ejemplo.com"]


def test_si_no_hay_a_quien_avisar_en_el_dueno_no_pasa_nada(pedido, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())  # la alumna no tiene correo y no hay dueño con correo
    assert mailoutbox == [] and CorreoSaliente.objects.count() == 0


def test_un_alumno_sin_correo_no_recibe_aviso_pero_el_dueno_si(pedido, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert a_quien(mailoutbox) == ["duena@ejemplo.com"]


def test_sin_la_direccion_del_sitio_el_correo_no_lleva_enlaces_rotos(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert "http" not in mailoutbox[0].body and "/pedidos/" not in mailoutbox[0].body


def test_los_correos_llevan_la_firma_que_eligio_el_dueno(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.firma_correos = "El equipo de Cursosia"
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert mailoutbox[0].body.rstrip().endswith("El equipo de Cursosia")


def test_con_la_firma_vacia_el_correo_no_termina_con_lineas_de_sobra(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.firma_correos = "   "
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert mailoutbox[0].body == mailoutbox[0].body.rstrip()


def test_la_firma_con_espacios_y_saltos_alrededor_se_recorta(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.firma_correos = "\n  El equipo  \n\n"
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert mailoutbox[0].body.endswith("\n\nEl equipo")


def test_los_avisos_se_pueden_pausar_desde_los_ajustes(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.avisos_por_correo = False
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert mailoutbox == [] and CorreoSaliente.objects.count() == 0


def test_el_remitente_lleva_el_nombre_del_sitio_y_la_direccion_del_entorno(con_comprobante, settings, mailoutbox):
    assert mailoutbox[0].from_email == f"Cursosia <{settings.DEFAULT_FROM_EMAIL}>"


def test_un_nombre_de_sitio_con_saltos_de_linea_no_rompe_el_remitente(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    AjustesSitio.cargar()  # la fila tiene que existir: un update sobre una tabla vacía no cambia nada y la prueba no probaría nada
    AjustesSitio.objects.filter(pk=1).update(nombre_sitio="Cursosia\r\nBcc: robo@ejemplo.com")
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert mailoutbox[0].from_email.startswith('"Cursosia Bcc: robo@ejemplo.com" <') and "\n" not in mailoutbox[0].from_email and "\r" not in mailoutbox[0].from_email and mailoutbox[0].bcc == []


def test_el_alumno_puede_responder_al_correo_de_contacto(pedido, alumna, con_contacto, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert next(m for m in mailoutbox if m.to == ["ana@ejemplo.com"]).reply_to == ["contacto@ejemplo.com"]


# --- aprobar y rechazar ---


def test_al_aprobar_el_alumno_recibe_el_aviso_con_el_enlace_al_curso(con_comprobante, dueno, curso_de_pago, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        aprobar(con_comprobante.pk, dueno, base="https://lms.ejemplo.com")
    assert len(mailoutbox) == 1 and mailoutbox[0].to == ["ana@ejemplo.com"]
    assert "aprobado" in mailoutbox[0].subject and f"https://lms.ejemplo.com{curso_de_pago.get_absolute_url()}" in mailoutbox[0].body


def test_aprobar_dos_veces_manda_un_solo_correo(con_comprobante, dueno, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        aprobar(con_comprobante.pk, dueno)
        aprobar(con_comprobante.pk, dueno)
    assert len(mailoutbox) == 1 and CorreoSaliente.objects.filter(tipo="pago_aprobado").count() == 1


def test_al_rechazar_el_alumno_recibe_el_motivo(con_comprobante, dueno, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        rechazar(con_comprobante.pk, dueno, "No se ve el monto", base="https://lms.ejemplo.com")
    assert len(mailoutbox) == 1 and "No se ve el monto" in mailoutbox[0].body
    assert f"https://lms.ejemplo.com{con_comprobante.get_absolute_url()}" in mailoutbox[0].body


def test_rechazar_dos_veces_manda_un_solo_correo(con_comprobante, dueno, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        rechazar(con_comprobante.pk, dueno, "Foto borrosa")
        rechazar(con_comprobante.pk, dueno, "Otro motivo")
    assert len(mailoutbox) == 1


def test_un_rechazo_que_falla_por_las_reglas_no_manda_correo(pedido, alumna, dueno, django_capture_on_commit_callbacks, mailoutbox):
    from cursos.pagos import PagoError

    with django_capture_on_commit_callbacks(execute=True), pytest.raises(PagoError):
        rechazar(pedido.pk, dueno, "Falta el comprobante")  # sin comprobante: no hay nada que rechazar
    assert mailoutbox == []


def test_si_aprobar_se_deshace_no_sale_ningun_correo_ni_queda_registro(con_comprobante, dueno, monkeypatch, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()

    def falla(*args, **kwargs):
        raise RuntimeError("la base se cayó")

    monkeypatch.setattr(pagos.Inscripcion.objects, "get_or_create", falla)
    with django_capture_on_commit_callbacks(execute=True), pytest.raises(RuntimeError):
        aprobar(con_comprobante.pk, dueno)
    assert mailoutbox == [] and not CorreoSaliente.objects.filter(tipo="pago_aprobado").exists()


def test_el_correo_no_sale_antes_de_que_la_transaccion_se_confirme(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=False) as pendientes:
        subir_comprobante(pedido.pk, subida_png())
        assert mailoutbox == []  # todavía no: falta confirmar
    assert len(pendientes) >= 1
    for funcion in pendientes:
        funcion()
    assert len(mailoutbox) == 1


# --- el formulario de contacto ---


def escribir(client, **cambios):
    datos = {"nombre": "Beto Ruiz", "correo": "beto@ejemplo.com", "mensaje": "Quiero saber más del curso de Django.", **cambios}
    return client.post(reverse("paginas:contacto"), datos)


def test_un_mensaje_de_contacto_le_avisa_al_dueno_y_responder_contesta_a_quien_escribio(client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = escribir(client)
    assert respuesta.status_code == 302 and len(mailoutbox) == 1
    assert mailoutbox[0].to == ["duena@ejemplo.com"] and mailoutbox[0].reply_to == ["beto@ejemplo.com"]
    assert "Beto Ruiz" in mailoutbox[0].subject and "Quiero saber más del curso de Django." in mailoutbox[0].body


def test_el_aviso_de_contacto_va_al_correo_de_contacto_del_sitio(client, dueno, con_contacto, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    assert a_quien(mailoutbox) == ["contacto@ejemplo.com"]


def test_un_nombre_con_saltos_de_linea_no_se_cuela_en_el_asunto(client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = escribir(client, nombre="Beto\r\nBcc: robo@ejemplo.com")
    assert respuesta.status_code == 302 and len(mailoutbox) == 1
    assert "\n" not in mailoutbox[0].subject and mailoutbox[0].bcc == []


def test_un_mensaje_de_contacto_con_el_aviso_pausado_se_guarda_sin_correo(client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    ajustes = AjustesSitio.cargar()
    ajustes.avisos_por_correo = False
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    assert MensajeContacto.objects.count() == 1 and mailoutbox == []


def test_un_mensaje_invalido_no_manda_correo(client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client, mensaje="corto")
    assert mailoutbox == [] and MensajeContacto.objects.count() == 0


# --- cuando el servidor de correo falla ---


class CorreoCaido(BaseEmailBackend):
    """Un servidor de correo que no responde: todo envío falla."""

    def send_messages(self, mensajes):
        raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")


class CorreoConClaveMala(BaseEmailBackend):
    def send_messages(self, mensajes):
        raise smtplib.SMTPAuthenticationError(535, b"clave incorrecta " + b"x" * 500)


@pytest.fixture
def servidor_caido(settings):
    settings.EMAIL_BACKEND = f"{__name__}.CorreoCaido"


def test_si_el_servidor_de_correo_cae_el_contacto_igual_se_guarda_y_la_persona_no_ve_un_error(client, dueno, servidor_caido, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        respuesta = escribir(client)
    assert respuesta.status_code == 302 and MensajeContacto.objects.count() == 1


def test_el_correo_que_falla_queda_registrado_como_fallido_con_su_error(client, dueno, servidor_caido, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    correo = CorreoSaliente.objects.get()
    assert correo.estado == "fallido" and correo.intentos == 1 and correo.enviado is None
    assert "SMTPServerDisconnected" in correo.error and "Connection unexpectedly closed" in correo.error


def test_si_el_servidor_de_correo_cae_aprobar_un_pago_igual_funciona(con_comprobante, dueno, alumna, servidor_caido, curso_de_pago, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        _, cambio = aprobar(con_comprobante.pk, dueno)
    assert cambio and Inscripcion.objects.filter(alumno=alumna, curso=curso_de_pago).exists()
    assert CorreoSaliente.objects.get(tipo="pago_aprobado").estado == "fallido"


def test_el_error_guardado_no_pasa_de_300_letras_y_va_en_una_linea(client, dueno, settings, django_capture_on_commit_callbacks):
    settings.EMAIL_BACKEND = f"{__name__}.CorreoConClaveMala"
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    error = CorreoSaliente.objects.get().error
    assert len(error) <= 300 and "\n" not in error and error.startswith("SMTPAuthenticationError")


def test_un_correo_fallido_se_reintenta_y_sale_cuando_el_servidor_vuelve(client, dueno, servidor_caido, settings, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    salieron, siguen = correos.reintentar(CorreoSaliente.objects.all())
    correo = CorreoSaliente.objects.get()
    assert (salieron, siguen) == (1, 0) and len(mailoutbox) == 1
    assert correo.estado == "enviado" and correo.intentos == 2 and correo.error == "" and correo.enviado is not None


def test_si_el_servidor_sigue_caido_el_reintento_cuenta_otro_intento(client, dueno, servidor_caido, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    assert correos.reintentar(CorreoSaliente.objects.all()) == (0, 1)
    assert CorreoSaliente.objects.get().intentos == 2


def test_un_correo_ya_enviado_no_se_reenvia_ni_con_reintentar_ni_directo(client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    pk = CorreoSaliente.objects.get().pk
    assert correos.reintentar(CorreoSaliente.objects.all()) == (0, 0)
    assert correos.enviar(pk) is False and len(mailoutbox) == 1


def test_enviar_un_correo_que_ya_no_existe_no_falla():
    assert correos.enviar(99999) is False


def test_el_correo_se_guarda_con_el_cuerpo_para_poder_reintentarlo(client, dueno, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    correo = CorreoSaliente.objects.get()
    assert correo.destinatario == "duena@ejemplo.com" and "Quiero saber más" in correo.cuerpo and correo.responder_a == "beto@ejemplo.com" and correo.tipo == "aviso_contacto"


def test_el_asunto_guardado_cabe_en_la_columna(client, dueno, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client, nombre="N" * 80)
    assert len(CorreoSaliente.objects.get().asunto) <= 200


# --- el panel ---


def correr_accion(admin_client, correos_elegidos):
    return admin_client.post(
        reverse("admin:paginas_correosaliente_changelist"),
        {"action": "reintentar_fallidos", "_selected_action": [c.pk for c in correos_elegidos]}, follow=True,
    )


@pytest.fixture
def correo_fallido(client, dueno, con_contacto, servidor_caido, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    return CorreoSaliente.objects.get()


def test_el_dueno_ve_los_correos_enviados_en_el_panel(admin_client, correo_fallido):
    html = admin_client.get(reverse("admin:paginas_correosaliente_changelist")).content.decode()
    assert "Mensaje de contacto de Beto Ruiz" in html and "Falló" in html


def test_la_ficha_de_un_correo_muestra_el_error_y_nada_se_edita(admin_client, correo_fallido):
    html = admin_client.get(reverse("admin:paginas_correosaliente_change", args=[correo_fallido.pk])).content.decode()
    assert "SMTPServerDisconnected" in html and "<textarea" not in html and 'name="asunto"' not in html


def test_en_el_panel_no_se_agregan_ni_se_editan_correos(admin_client, correo_fallido):
    assert admin_client.get(reverse("admin:paginas_correosaliente_add")).status_code == 403
    respuesta = admin_client.post(reverse("admin:paginas_correosaliente_change", args=[correo_fallido.pk]), {"asunto": "otro"})
    correo_fallido.refresh_from_db()
    assert respuesta.status_code == 403 and correo_fallido.asunto != "otro"


def test_la_accion_reintenta_los_fallidos_y_avisa_cuantos_salieron(admin_client, correo_fallido, settings, mailoutbox):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    respuesta = correr_accion(admin_client, [correo_fallido])
    assert "1 correo enviado esta vez" in respuesta.content.decode() and len(mailoutbox) == 1


def test_la_accion_avisa_cuando_siguen_fallando(admin_client, correo_fallido):
    assert "1 siguen fallando" in correr_accion(admin_client, [correo_fallido]).content.decode()


def test_la_accion_con_correos_que_no_fallaron_lo_dice_y_no_reenvia(admin_client, client, dueno, django_capture_on_commit_callbacks, mailoutbox):
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    mailoutbox.clear()
    respuesta = correr_accion(admin_client, CorreoSaliente.objects.all())
    assert "había fallado" in respuesta.content.decode() and mailoutbox == []


def test_la_accion_de_reintentar_exige_ser_el_dueno_aunque_la_llamen_a_mano(correo_fallido):
    miembro = Usuario.objects.create_user(username="miembro", password="clave-de-prueba-123", is_staff=True)
    peticion = RequestFactory().post("/")
    peticion.user = miembro
    with pytest.raises(PermissionDenied):
        CorreoSalienteAdmin(CorreoSaliente, site).reintentar_fallidos(peticion, CorreoSaliente.objects.all())
    assert CorreoSaliente.objects.get().intentos == 1


def test_solo_el_dueno_tiene_permiso_de_reintentar(dueno):
    miembro = Usuario.objects.create_user(username="miembro", password="clave-de-prueba-123", is_staff=True)
    panel = CorreoSalienteAdmin(CorreoSaliente, site)
    peticion_dueno, peticion_miembro = RequestFactory().get("/"), RequestFactory().get("/")
    peticion_dueno.user, peticion_miembro.user = dueno, miembro
    assert panel.has_reintentar_permission(peticion_dueno) and not panel.has_reintentar_permission(peticion_miembro)


def test_el_instructor_no_ve_los_correos_en_el_panel(client, correo_fallido):
    instructor = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    assert client.force_login(instructor) is None
    assert client.get(reverse("admin:paginas_correosaliente_changelist")).status_code == 403


def test_el_dueno_cambia_la_firma_y_el_interruptor_de_avisos_desde_los_ajustes(admin_client):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Cursosia", "lema": "x", "texto_inicio": "y", "color_marca": "#2a62ee", "color_fondo": "#f6f7fb", "moneda": "Bs", "firma_correos": "Hasta pronto."}
    respuesta = admin_client.post("/admin/paginas/ajustessitio/1/change/", datos)  # sin marcar «avisos_por_correo»: queda apagado
    ajustes = AjustesSitio.cargar()
    assert respuesta.status_code == 302 and ajustes.firma_correos == "Hasta pronto." and ajustes.avisos_por_correo is False


def test_los_avisos_vienen_encendidos_en_los_ajustes_nuevos():
    assert AjustesSitio.cargar().avisos_por_correo is True


# --- los enlaces de los correos, desde las páginas y el panel reales ---


def mensaje_para(buzon, destinatario):
    return next(m for m in buzon if m.to == [destinatario])


def test_dos_superusuarios_con_el_mismo_correo_reciben_un_solo_aviso(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    Usuario.objects.create_superuser(username="copia", password="clave-de-prueba-123", email="duena@ejemplo.com")
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert a_quien(mailoutbox) == ["ana@ejemplo.com", "duena@ejemplo.com"]


def test_al_subir_desde_la_pagina_los_enlaces_usan_la_direccion_de_quien_pidio(client, pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    client.force_login(alumna)
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("cursos:pedido_subir", args=[pedido.pk]), {"comprobante": subida_png()})
    assert f"http://testserver{pedido.get_absolute_url()}" in mensaje_para(mailoutbox, "ana@ejemplo.com").body
    assert f"http://testserver{reverse('admin:cursos_pedido_change', args=[pedido.pk])}" in mensaje_para(mailoutbox, "duena@ejemplo.com").body


def test_con_la_direccion_del_sitio_configurada_los_enlaces_usan_esa(client, pedido, alumna, dueno, subida_png, settings, django_capture_on_commit_callbacks, mailoutbox):
    settings.SITIO_URL = "https://lms.yase.my"
    client.force_login(alumna)
    with django_capture_on_commit_callbacks(execute=True):
        client.post(reverse("cursos:pedido_subir", args=[pedido.pk]), {"comprobante": subida_png()})
    assert f"https://lms.yase.my{pedido.get_absolute_url()}" in mensaje_para(mailoutbox, "ana@ejemplo.com").body


def test_aprobar_desde_la_ficha_manda_el_correo_con_el_enlace_al_curso(admin_client, con_comprobante, curso_de_pago, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(reverse("admin:cursos_pedido_change", args=[con_comprobante.pk]), {"decision": "aprobar", "motivo_rechazo": ""})
    assert f"http://testserver{curso_de_pago.get_absolute_url()}" in mensaje_para(mailoutbox, "ana@ejemplo.com").body


def test_rechazar_desde_la_ficha_manda_el_correo_con_el_motivo_y_el_enlace(admin_client, con_comprobante, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(reverse("admin:cursos_pedido_change", args=[con_comprobante.pk]), {"decision": "rechazar", "motivo_rechazo": "No se ve el monto"})
    cuerpo = mensaje_para(mailoutbox, "ana@ejemplo.com").body
    assert "No se ve el monto" in cuerpo and f"http://testserver{con_comprobante.get_absolute_url()}" in cuerpo


def test_la_accion_de_aprobar_manda_un_correo_por_pedido_aprobado(admin_client, con_comprobante, curso_de_pago, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(
            reverse("admin:cursos_pedido_changelist"), {"action": "aprobar_pedidos", "_selected_action": [con_comprobante.pk]}
        )
    assert f"http://testserver{curso_de_pago.get_absolute_url()}" in mensaje_para(mailoutbox, "ana@ejemplo.com").body


# --- huecos que encontraron las mutaciones ---


def test_el_correo_saluda_con_el_nombre_completo_si_lo_tiene(pedido, alumna, subida_png, django_capture_on_commit_callbacks, mailoutbox):
    alumna.first_name, alumna.last_name = "Ana", "Pérez"
    alumna.save()
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert "Hola Ana Pérez," in mensaje_para(mailoutbox, "ana@ejemplo.com").body


def test_un_correo_sin_destinatario_no_se_da_por_enviado(django_capture_on_commit_callbacks, mailoutbox):
    correo = CorreoSaliente.objects.create(tipo="aviso_contacto", destinatario="", asunto="Hola", cuerpo="Hola")
    assert correos.enviar(correo.pk) is False
    correo.refresh_from_db()
    assert correo.estado == "fallido" and "no tiene a quién enviarse" in correo.error and mailoutbox == []


def test_los_avisos_del_dueno_no_se_guardan_para_quien_no_tiene_correo(pedido, alumna, dueno, subida_png, django_capture_on_commit_callbacks):
    Usuario.objects.create_superuser(username="sincorreo", password="clave-de-prueba-123", email="")
    with django_capture_on_commit_callbacks(execute=True):
        subir_comprobante(pedido.pk, subida_png())
    assert not CorreoSaliente.objects.filter(destinatario="").exists()
    assert CorreoSaliente.objects.filter(estado="fallido").count() == 0


def test_preparar_recorta_un_asunto_larguisimo_y_lo_deja_en_una_linea(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        correo = correos.preparar("aviso_contacto", "duena@ejemplo.com", "Linea uno\r\nBcc: robo@ejemplo.com " + "x" * 400, "cuerpo")
    assert len(correo.asunto) == 200 and "\n" not in correo.asunto and "\r" not in correo.asunto


def test_enviar_bloquea_el_correo_mientras_lo_manda(client, dueno, django_capture_on_commit_callbacks):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    correo = CorreoSaliente.objects.create(tipo="aviso_contacto", destinatario="duena@ejemplo.com", asunto="Hola", cuerpo="Hola")
    with CaptureQueriesContext(connection) as consultas:
        correos.enviar(correo.pk)
    assert any("FOR UPDATE" in c["sql"].upper() for c in consultas)


@pytest.mark.parametrize("accion", ["aprobar", "rechazar"])
def test_con_los_avisos_pausados_ni_aprobar_ni_rechazar_mandan_correo(con_comprobante, dueno, accion, django_capture_on_commit_callbacks, mailoutbox):
    mailoutbox.clear()
    ajustes = AjustesSitio.cargar()
    ajustes.avisos_por_correo = False
    ajustes.save()
    with django_capture_on_commit_callbacks(execute=True):
        aprobar(con_comprobante.pk, dueno) if accion == "aprobar" else rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    assert mailoutbox == [] and not CorreoSaliente.objects.filter(tipo__in=["pago_aprobado", "pago_rechazado"]).exists()


@pytest.mark.parametrize("accion", ["aprobar", "rechazar"])
def test_un_alumno_sin_correo_no_recibe_el_aviso_de_aprobar_ni_de_rechazar(con_comprobante, dueno, alumna, accion, django_capture_on_commit_callbacks, mailoutbox):
    alumna.email = ""
    alumna.save()
    mailoutbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        aprobar(con_comprobante.pk, dueno) if accion == "aprobar" else rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    assert mailoutbox == [] and not CorreoSaliente.objects.filter(destinatario="").exists()


def test_un_nombre_larguisimo_se_recorta_en_el_asunto_del_aviso_de_contacto(dueno, django_capture_on_commit_callbacks):
    from types import SimpleNamespace

    mensaje = SimpleNamespace(nombre="N" * 120, correo="beto@ejemplo.com", mensaje="Un mensaje de prueba largo.")  # el formulario lo limita a 80; la función no se fía
    with django_capture_on_commit_callbacks(execute=True):
        correos.avisar_contacto(mensaje)
    assert CorreoSaliente.objects.get().asunto == "Mensaje de contacto de " + "N" * 80
