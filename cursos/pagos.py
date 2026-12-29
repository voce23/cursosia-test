"""Comprar un curso de pago: crear el pedido y subir el comprobante (docs/PAGOS.md). Aprobar y rechazar llegan en la etapa 46.

Funciones sueltas que no saben nada de páginas ni del panel: así las usan igual las vistas y las pruebas.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from paginas.models import AjustesSitio

from .models import Pedido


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


def subir_comprobante(pedido_pk, archivo):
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
        pedido.save()
    if anterior and anterior != pedido.comprobante.name:
        try:
            pedido.comprobante.storage.delete(anterior)
        except OSError:  # no se pudo borrar el viejo: no es motivo para fallar, el nuevo ya quedó guardado
            pass
    return pedido
