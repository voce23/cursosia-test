"""Comprar un curso de pago: crear el pedido, subir el comprobante, aprobarlo y rechazarlo (docs/PAGOS.md).

Funciones sueltas que no saben nada de páginas ni del panel: así las usan igual las vistas y las pruebas.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from paginas import correos
from paginas.models import AjustesSitio

from .models import Inscripcion, Pedido

MOTIVO_MAXIMO = Pedido._meta.get_field("motivo_rechazo").max_length


class PagoError(Exception):
    """Algo que el alumno (o el dueño) puede leer tal cual: el mensaje ya viene listo para mostrarse."""


def pedido_abierto_de(alumno, curso):
    """El pedido sin resolver de esta persona en este curso, o None."""
    return Pedido.objects.filter(alumno=alumno, curso=curso, estado__in=Pedido.ABIERTOS).first()


def crear_pedido(alumno, curso):
    """Devuelve (pedido, creado). Si la persona ya tiene un pedido abierto de este curso, devuelve ese: pulsar «Comprar» dos veces no duplica.

    El monto y la moneda se copian ahora: si el precio cambia después, este pedido sigue valiendo lo que se le dijo a la persona.
    """
    if curso.es_gratis:
        raise PagoError("Este curso es gratis: no hay nada que pagar.")
    existente = pedido_abierto_de(alumno, curso)
    if existente:
        return existente, False
    try:
        with transaction.atomic():  # si la base rechaza el pedido, esta mini-transacción se deshace sola y el resto sigue sano
            pedido = Pedido.objects.create(alumno=alumno, curso=curso, monto=curso.precio, moneda=AjustesSitio.cargar().moneda)
        return pedido, True
    except IntegrityError:  # dos pedidos casi a la vez (doble clic en dos pestañas): la base dejó pasar solo uno; devolvemos ese
        return pedido_abierto_de(alumno, curso), False


def subir_comprobante(pedido_pk, archivo, *, base=""):
    """Guarda el comprobante y deja el pedido «en revisión». Sirve también para subir otro después de un rechazo, o para corregir uno equivocado.

    El pedido se bloquea mientras se cambia: si el dueño lo aprueba justo ahora, o llegan dos subidas a la vez, se turnan.
    NO revisa el archivo (peso, tipo, contenido): eso lo hace el formulario con `validar_comprobante` antes de llegar aquí.
    El comprobante anterior se borra del disco: si no, cada corrección dejaría un archivo huérfano.
    """
    with transaction.atomic():
        pedido = Pedido.objects.select_for_update().get(pk=pedido_pk)
        if not pedido.esta_abierto:
            raise PagoError("Este pedido ya está aprobado: no hace falta subir nada más.")
        anterior = pedido.comprobante.name if pedido.comprobante else ""
        pedido.comprobante = archivo
        pedido.estado = "en_revision"
        pedido.comprobante_subido = timezone.now()
        pedido.motivo_rechazo = ""
        pedido.revisado = pedido.revisado_por = None  # vuelve a estar por revisar: la revisión anterior ya no vale
        pedido.save()
        correos.avisar_comprobante_recibido(pedido, base)  # sale cuando esta transacción se confirme
    if anterior and anterior != pedido.comprobante.name:
        try:
            pedido.comprobante.storage.delete(anterior)
        except OSError:  # no se pudo borrar el viejo: no es motivo para fallar, el nuevo ya quedó guardado
            pass
    return pedido


def aprobar(pedido_pk, por, *, base=""):
    """Aprueba el pedido y deja inscrita a la persona. Devuelve (pedido, cambio): `cambio` es False si ya estaba aprobado.

    Aprobar dos veces no duplica nada: el pedido se bloquea, y el segundo intento ve el estado que dejó el primero y no hace nada.
    Todo ocurre en una transacción: si la inscripción falla, el pedido NO queda aprobado (nadie paga y se queda sin acceso).
    Si el dueño ya había inscrito a la persona a mano, esa inscripción se respeta. Se puede aprobar sin comprobante (un pago en
    efectivo o por WhatsApp) y también un pedido rechazado (el dueño cambió de idea). `por` es quien lo aprueba.
    """
    with transaction.atomic():
        pedido = Pedido.objects.select_for_update(of=("self",)).get(pk=pedido_pk)
        if pedido.estado == "aprobado":
            return pedido, False
        pedido.estado = "aprobado"
        pedido.motivo_rechazo = ""
        pedido.revisado = timezone.now()
        pedido.revisado_por = por
        pedido.save(update_fields=["estado", "motivo_rechazo", "revisado", "revisado_por"])
        Inscripcion.objects.get_or_create(alumno_id=pedido.alumno_id, curso_id=pedido.curso_id, defaults={"origen": "pago"})
        correos.avisar_pago_aprobado(pedido, base)  # solo la vez que SÍ cambió: aprobar dos veces no manda dos correos
    return pedido, True


def rechazar(pedido_pk, por, motivo, *, base=""):
    """Rechaza el comprobante con un motivo que la persona va a leer. Devuelve (pedido, cambio): `cambio` es False si ya estaba rechazado.

    Solo se rechaza lo que está en revisión. Un pedido aprobado no se rechaza (para quitarle el acceso se borra su inscripción), y uno
    sin comprobante no tiene nada que rechazar. La persona puede subir otro comprobante después.
    """
    motivo = " ".join((motivo or "").split())  # sin saltos ni espacios de más
    if not motivo:
        raise PagoError("Escribe el motivo: la persona lo lee para saber qué corregir.")
    if len(motivo) > MOTIVO_MAXIMO:
        raise PagoError(f"El motivo tiene {len(motivo)} letras: el máximo es {MOTIVO_MAXIMO}.")
    with transaction.atomic():
        pedido = Pedido.objects.select_for_update(of=("self",)).get(pk=pedido_pk)
        if pedido.estado == "rechazado":
            return pedido, False
        if pedido.estado == "aprobado":
            raise PagoError("Este pedido ya está aprobado: no se rechaza. Para quitarle el acceso, borra su inscripción en «Inscripciones».")
        if pedido.estado == "pendiente":
            raise PagoError("Todavía no subió comprobante: no hay nada que rechazar.")
        pedido.estado = "rechazado"
        pedido.motivo_rechazo = motivo
        pedido.revisado = timezone.now()
        pedido.revisado_por = por
        pedido.save(update_fields=["estado", "motivo_rechazo", "revisado", "revisado_por"])
        correos.avisar_pago_rechazado(pedido, base)
    return pedido, True
