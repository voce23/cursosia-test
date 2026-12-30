"""Los correos que el sitio manda por su cuenta (docs/CORREOS.md): avisos de pagos al alumno y avisos al dueño.

Cada correo se guarda primero en la base (`CorreoSaliente`) y se envía DESPUÉS de que la transacción que lo pidió se confirme
(`transaction.on_commit`): si la aprobación de un pago se deshace, no sale ningún correo que diga que se aprobó. Un servidor de correo
caído NUNCA rompe lo que la persona estaba haciendo: el correo queda como «falló» y se reintenta desde el panel.
La recuperación de contraseña NO pasa por aquí (la hacen las vistas de Django, y su enlace secreto no debe guardarse en la base).
"""
import logging
from email.utils import formataddr, parseaddr

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import localize

from .models import AjustesSitio, CorreoSaliente

registro = logging.getLogger(__name__)

ASUNTO_MAXIMO = CorreoSaliente._meta.get_field("asunto").max_length
ERROR_MAXIMO = CorreoSaliente._meta.get_field("error").max_length


def una_linea(texto, maximo=None):
    """Un texto en una sola línea: Django no deja pasar saltos de línea en los encabezados de un correo (asunto, remitente…)."""
    limpio = " ".join(str(texto or "").split())
    return limpio[:maximo] if maximo else limpio


def base_de(request):
    """La dirección del sitio para los enlaces de los correos: SITIO_URL si está, y si no, la del pedido que se está atendiendo."""
    if settings.SITIO_URL:
        return settings.SITIO_URL
    return request.build_absolute_uri("/").rstrip("/") if request is not None else ""


def enlace(base, ruta):
    """El enlace completo, o un texto vacío si no sabemos la dirección del sitio (sin ella, una ruta suelta no le sirve a nadie)."""
    return f"{base}{ruta}" if base else ""


def _nombre(usuario):
    return una_linea(usuario.get_full_name() or usuario.get_username())


def _monto(pedido):
    """«49,00 Bs»: con coma decimal, igual que lo ve la persona en el sitio."""
    return f"{localize(pedido.monto)} {pedido.moneda}"


def remitente(ajustes):
    """«Nombre del sitio <dirección>»: la dirección sale del .env (DEFAULT_FROM_EMAIL), el nombre de los ajustes."""
    _, direccion = parseaddr(settings.DEFAULT_FROM_EMAIL)
    return formataddr((una_linea(ajustes.nombre_sitio, 60), direccion or settings.DEFAULT_FROM_EMAIL))


def destinatarios_del_dueno(ajustes):
    """A quién le llegan los avisos del dueño: el correo de contacto del sitio o, si no hay, los correos de los superusuarios activos."""
    if ajustes.correo_contacto:
        return [ajustes.correo_contacto]
    correos = get_user_model().objects.filter(is_superuser=True, is_active=True).exclude(email="").values_list("email", flat=True)
    return sorted(set(correos))


def _con_firma(cuerpo, ajustes):
    firma = ajustes.firma_correos.strip()
    return f"{cuerpo}\n\n{firma}" if firma else cuerpo


def preparar(tipo, destinatario, asunto, cuerpo, responder_a=""):
    """Guarda el correo y lo envía cuando la transacción actual se confirme (de inmediato si no hay ninguna). Devuelve el registro."""
    correo = CorreoSaliente.objects.create(
        tipo=tipo, destinatario=destinatario, asunto=una_linea(asunto, ASUNTO_MAXIMO), cuerpo=cuerpo, responder_a=responder_a
    )
    transaction.on_commit(lambda: enviar(correo.pk))
    return correo


def enviar(correo_pk):
    """Envía un correo guardado. Devuelve True si salió. Un correo ya enviado NO se vuelve a mandar. Nunca lanza una excepción por un fallo de envío."""
    with transaction.atomic():
        correo = CorreoSaliente.objects.select_for_update().filter(pk=correo_pk).first()
        if correo is None or correo.estado == "enviado":
            return False
        ajustes = AjustesSitio.cargar()
        mensaje = EmailMessage(
            subject=correo.asunto, body=correo.cuerpo, from_email=remitente(ajustes), to=[correo.destinatario],
            reply_to=[correo.responder_a] if correo.responder_a else None,
        )
        correo.intentos += 1
        try:
            if not mensaje.send(fail_silently=False):  # sin destinatario Django devuelve 0 y no manda nada: eso NO es un correo enviado
                raise ValueError("el correo no tiene a quién enviarse")
        except Exception as error:  # el servidor de correo puede fallar de mil formas (red, contraseña, tiempo): todas dejan el correo como «falló»
            correo.estado = "fallido"
            correo.error = una_linea(f"{type(error).__name__}: {error}", ERROR_MAXIMO)
            registro.warning("No se pudo enviar el correo %s a %s: %s", correo.pk, correo.destinatario, correo.error)
        else:
            correo.estado, correo.error, correo.enviado = "enviado", "", timezone.now()
        correo.save(update_fields=["estado", "error", "enviado", "intentos"])
        return correo.estado == "enviado"


def reintentar(correos):
    """Vuelve a mandar los correos que fallaron. Devuelve (los que salieron, los que siguen fallando). Los ya enviados se ignoran."""
    salieron = siguen = 0
    for pk in correos.filter(estado="fallido").values_list("pk", flat=True):
        if enviar(pk):
            salieron += 1
        else:
            siguen += 1
    return salieron, siguen


# --- los avisos ---


def avisar_comprobante_recibido(pedido, base=""):
    """Al alumno («recibimos tu comprobante») y al dueño («hay uno por revisar»)."""
    ajustes = AjustesSitio.cargar()
    if not ajustes.avisos_por_correo:
        return
    alumno = pedido.alumno
    if alumno.email:
        ruta = enlace(base, pedido.get_absolute_url())
        cuerpo = (
            f"Hola {_nombre(alumno)},\n\nRecibimos tu comprobante del pedido {pedido.referencia} por «{pedido.curso}» "
            f"({_monto(pedido)}). Lo vamos a revisar y, cuando lo aprobemos, quedas inscrito."
        )
        if ruta:
            cuerpo += f"\n\nPuedes ver cómo va tu pedido aquí: {ruta}"
        preparar("comprobante_recibido", alumno.email, f"Recibimos tu comprobante ({pedido.referencia})", _con_firma(cuerpo, ajustes), ajustes.correo_contacto)
    ruta_panel = enlace(base, reverse("admin:cursos_pedido_change", args=[pedido.pk]))
    cuerpo_dueno = f"{_nombre(alumno)} subió el comprobante del pedido {pedido.referencia}: «{pedido.curso}», {_monto(pedido)}."
    if ruta_panel:
        cuerpo_dueno += f"\n\nRevísalo aquí: {ruta_panel}"
    for destinatario in destinatarios_del_dueno(ajustes):
        preparar("aviso_comprobante", destinatario, f"Comprobante por revisar: {pedido.referencia} ({_nombre(alumno)})", cuerpo_dueno)


def avisar_pago_aprobado(pedido, base=""):
    ajustes = AjustesSitio.cargar()
    if not ajustes.avisos_por_correo or not pedido.alumno.email:
        return
    ruta = enlace(base, pedido.curso.get_absolute_url())
    cuerpo = f"Hola {_nombre(pedido.alumno)},\n\n¡Tu pago del pedido {pedido.referencia} fue aprobado! Ya estás inscrito en «{pedido.curso}»."
    if ruta:
        cuerpo += f"\n\nEntra al curso aquí: {ruta}"
    preparar("pago_aprobado", pedido.alumno.email, f"Tu pago fue aprobado ({pedido.referencia})", _con_firma(cuerpo, ajustes), ajustes.correo_contacto)


def avisar_pago_rechazado(pedido, base=""):
    ajustes = AjustesSitio.cargar()
    if not ajustes.avisos_por_correo or not pedido.alumno.email:
        return
    ruta = enlace(base, pedido.get_absolute_url())
    cuerpo = (
        f"Hola {_nombre(pedido.alumno)},\n\nNo pudimos aprobar el comprobante del pedido {pedido.referencia} por «{pedido.curso}».\n\n"
        f"Motivo: {pedido.motivo_rechazo}\n\nPuedes subir otro comprobante."
    )
    if ruta:
        cuerpo += f" Hazlo aquí: {ruta}"
    preparar("pago_rechazado", pedido.alumno.email, f"No pudimos aprobar tu comprobante ({pedido.referencia})", _con_firma(cuerpo, ajustes), ajustes.correo_contacto)


def avisar_contacto(mensaje):
    """Al dueño, cuando alguien escribe desde la página de contacto. «Responder» contesta directo a esa persona."""
    ajustes = AjustesSitio.cargar()
    if not ajustes.avisos_por_correo:
        return
    cuerpo = f"{una_linea(mensaje.nombre)} ({mensaje.correo}) escribió desde la página de contacto:\n\n{mensaje.mensaje}"
    for destinatario in destinatarios_del_dueno(ajustes):
        preparar("aviso_contacto", destinatario, f"Mensaje de contacto de {una_linea(mensaje.nombre, 80)}", cuerpo, responder_a=mensaje.correo)
