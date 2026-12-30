from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetConfirmView, PasswordResetView
from django.conf import settings
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from paginas.correos import remitente, una_linea
from paginas.models import AjustesSitio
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


def _validez():
    """Cuánto vale el enlace de recuperar contraseña, dicho para una persona («1 hora», «30 minutos»)."""
    segundos = settings.PASSWORD_RESET_TIMEOUT
    if segundos % 3600 == 0:
        horas = segundos // 3600
        return f"{horas} hora" if horas == 1 else f"{horas} horas"
    minutos = max(1, round(segundos / 60))
    return f"{minutos} minuto" if minutos == 1 else f"{minutos} minutos"


class RecuperarView(PasswordResetView):
    """Pide el correo y manda el enlace. Responde lo MISMO exista o no la cuenta (Django no revela cuáles correos tienen cuenta).

    El correo lo arma Django: no pasa por el registro de «correos enviados», porque su enlace es secreto y no debe quedar en la base.
    """

    template_name = "cuentas/recuperar.html"
    email_template_name = "cuentas/correo_recuperar.txt"
    subject_template_name = "cuentas/correo_recuperar_asunto.txt"
    success_url = reverse_lazy("cuentas:recuperar_enviado")
    extra_context = {"noindex": True}

    def form_valid(self, form):
        ajustes = AjustesSitio.cargar()
        self.from_email = remitente(ajustes)  # «Nombre del sitio <dirección>», como los demás correos del sitio
        self.extra_email_context = {"nombre_sitio": una_linea(ajustes.nombre_sitio, 60), "firma": ajustes.firma_correos.strip(), "validez": _validez()}
        return super().form_valid(form)


class ConfirmarView(PasswordResetConfirmView):
    template_name = "cuentas/recuperar_confirmar.html"
    success_url = reverse_lazy("cuentas:recuperar_listo")
    extra_context = {"noindex": True}
