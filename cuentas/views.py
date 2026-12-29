from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render

from paginas.seo import sin_indexar

from .forms import RegistroForm


@sin_indexar
def registro(request):
    if request.user.is_authenticated:
        return redirect("paginas:inicio")
    if request.method == "POST":
        formulario = RegistroForm(request.POST)
        if formulario.is_valid():
            usuario = formulario.save()  # la contraseña se guarda cifrada (hash), nunca tal cual
            login(request, usuario)
            messages.success(request, f"¡Bienvenido, {usuario.username}! Tu cuenta está lista.")
            return redirect("paginas:inicio")
    else:
        formulario = RegistroForm()
    return render(request, "cuentas/registro.html", {"formulario": formulario, "noindex": True})


@sin_indexar
@login_required
def mi_cuenta(request):
    # los cursos en los que está inscrita, con su avance: una sola consulta para todos (distinct: las dos uniones no se multiplican entre sí)
    inscripciones = (
        request.user.inscripciones.filter(curso__publicado=True)
        .select_related("curso")
        .annotate(total=Count("curso__modulos__lecciones", distinct=True), hechas=Count("completadas", distinct=True))
        .order_by("curso__titulo")
    )
    mis_cursos = [{"curso": i.curso, "total": i.total, "hechas": i.hechas, "porcentaje": round(100 * i.hechas / i.total) if i.total else 0} for i in inscripciones]
    mis_pedidos = request.user.pedidos.select_related("curso")  # los de pago: para volver a uno que dejó a medias (subir el comprobante, ver cómo va)
    return render(request, "cuentas/mi_cuenta.html", {"mis_cursos": mis_cursos, "mis_pedidos": mis_pedidos, "noindex": True})
