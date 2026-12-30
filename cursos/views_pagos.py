"""Las páginas de la compra de un curso de pago: el pedido, el comprobante y el QR (docs/PAGOS.md)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST

from paginas.apariencia import TIPOS_DE_LOGO, extension_de
from paginas.correos import base_de
from paginas.models import AjustesSitio
from paginas.seo import sin_indexar

from .acceso import es_de_la_casa, inscripcion_de
from .comprobantes import tipo_de
from .forms import ComprobanteForm
from .models import Pedido
from .pagos import PagoError, crear_pedido, subir_comprobante
from .views import publicados


def _pedido_visible(request, pk):
    """El pedido, solo para su alumno y para el dueño. Para los demás NO existe (404, no 403: ni siquiera se sabe que el número es de un pedido)."""
    pedido = get_object_or_404(Pedido.objects.select_related("curso", "alumno"), pk=pk)
    if pedido.alumno_id != request.user.pk and not request.user.is_superuser:
        raise Http404
    return pedido


@require_POST
def comprar(request, slug):
    """El botón «Comprar» de un curso de pago: crea el pedido (o vuelve al que ya había) y lleva a la página donde se paga."""
    curso = get_object_or_404(publicados(), slug=slug)
    if not request.user.is_authenticated:
        return redirect_to_login(curso.get_absolute_url())  # entra y vuelve a la página del curso, donde está el botón
    if curso.es_gratis:
        messages.info(request, "Este curso es gratis: no hay nada que comprar. Inscríbete desde su página.")
        return redirect(curso.get_absolute_url())
    if inscripcion_de(request.user, curso) or es_de_la_casa(request.user, curso):
        messages.info(request, "Ya tienes acceso a este curso: no necesitas comprarlo.")
        return redirect(curso.get_absolute_url())
    pedido, _ = crear_pedido(request.user, curso)
    return redirect(pedido)


@sin_indexar
@login_required
@cache_control(private=True)
def pagina_del_pedido(request, pk):
    """La página de un pedido: cuánto, cómo pagar (QR y datos), el código para la glosa, el formulario del comprobante y cómo va."""
    pedido = _pedido_visible(request, pk)
    es_el_alumno = pedido.alumno_id == request.user.pk
    contexto = {
        "pedido": pedido,
        "curso": pedido.curso,
        "formulario": ComprobanteForm(),
        "puede_subir": es_el_alumno and pedido.esta_abierto,
        "noindex": True,
    }
    return render(request, "cursos/pedido.html", contexto)


@require_POST
@sin_indexar
@login_required
def pedido_subir(request, pk):
    """Recibe el comprobante. Solo lo sube el alumno de ese pedido (el dueño lo mira, no lo reemplaza)."""
    pedido = _pedido_visible(request, pk)
    if pedido.alumno_id != request.user.pk:
        raise Http404
    formulario = ComprobanteForm(request.POST, request.FILES)
    if not formulario.is_valid():
        # se vuelve a mostrar la página del pedido con los avisos del formulario (400: lo enviado no sirve)
        contexto = {"pedido": pedido, "curso": pedido.curso, "formulario": formulario, "puede_subir": pedido.esta_abierto, "noindex": True}
        return render(request, "cursos/pedido.html", contexto, status=400)
    try:
        subir_comprobante(pedido.pk, formulario.cleaned_data["comprobante"], base=base_de(request))
    except PagoError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Recibimos tu comprobante. Lo vamos a revisar y, cuando lo aprobemos, quedas inscrito.")
    return redirect(pedido)


@login_required
@cache_control(private=True)
def pedido_comprobante(request, pk):
    """Abre el comprobante de un pedido: solo su alumno y el dueño. Las fotos se ven en el navegador; el PDF se descarga."""
    pedido = _pedido_visible(request, pk)
    if not pedido.comprobante:
        raise Http404
    try:
        abierto = pedido.comprobante.open("rb")
    except FileNotFoundError:  # el pedido dice que hay archivo pero ya no está en el disco: 404, no un error 500
        raise Http404
    extension = extension_de(pedido.comprobante.name)
    nombre = f"comprobante-{pedido.referencia}{extension}"
    return FileResponse(abierto, as_attachment=extension == ".pdf", filename=nombre, content_type=tipo_de(pedido.comprobante.name))


@login_required
@cache_control(private=True)
def pedido_qr(request, pk):
    """El QR de cobro, solo dentro de un pedido que todavía se puede pagar. Está en media/, que no se publica: esta es la única puerta."""
    pedido = _pedido_visible(request, pk)
    qr = AjustesSitio.cargar().qr_pago
    tipo = TIPOS_DE_LOGO.get(extension_de(qr.name)) if qr else None
    if not pedido.esta_abierto or tipo is None:
        raise Http404
    try:
        abierto = qr.open("rb")
    except FileNotFoundError:
        raise Http404
    return FileResponse(abierto, content_type=tipo)
