from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordResetConfirmView, PasswordResetView
from django.conf import settings
from django.db.models import Count
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

from paginas.correos import remitente, una_linea
from paginas.models import AjustesSitio
from paginas.seo import sin_indexar

from .forms import FormularioDeEntrada, RegistroForm
from .limites import dicho_para_una_persona, registrar, segundos_de_espera


class EntrarView(LoginView):
    """Entrar, con el límite de contraseñas equivocadas (cuentas/limites.py). Lo bloqueado responde 429 y dice cuántos segundos esperar."""

    template_name = "cuentas/entrar.html"
    authentication_form = FormularioDeEntrada
    extra_context = {"noindex": True}

    def form_invalid(self, form):
        respuesta = super().form_invalid(form)
        if form.espera:
            respuesta.status_code = 429
            respuesta.headers["Retry-After"] = str(form.espera)
        return respuesta


@sin_indexar
def registro(request):
    if request.user.is_authenticated:
        return redirect("paginas:inicio")
    if request.method == "POST":
        espera = segundos_de_espera("registro", request)
        if espera:  # demasiados intentos de crear cuentas desde la misma conexión
            messages.error(request, f"Se crearon demasiadas cuentas desde tu conexión. Espera {dicho_para_una_persona(espera)} y vuelve a intentarlo.")
            respuesta = render(request, "cuentas/registro.html", {"formulario": RegistroForm(), "noindex": True}, status=429)
            respuesta.headers["Retry-After"] = str(espera)
            return respuesta
        registrar("registro", request)  # cada intento cuenta, salga bien o mal: así tampoco se pueden adivinar nombres de usuario a toda velocidad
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
        correo = form.cleaned_data["email"]
        if segundos_de_espera("recuperar", self.request, correo):
            return redirect(self.get_success_url())  # pidió demasiadas veces: no se manda nada y NO se le dice (que no sirva para sondear)
        registrar("recuperar", self.request, correo)  # cuenta exista o no la cuenta: si no, el contador delataría qué correos tienen cuenta
        ajustes = AjustesSitio.cargar()
        self.from_email = remitente(ajustes)  # «Nombre del sitio <dirección>», como los demás correos del sitio
        self.extra_email_context = {"nombre_sitio": una_linea(ajustes.nombre_sitio, 60), "firma": ajustes.firma_correos.strip(), "validez": _validez()}
        return super().form_valid(form)


class ConfirmarView(PasswordResetConfirmView):
    template_name = "cuentas/recuperar_confirmar.html"
    success_url = reverse_lazy("cuentas:recuperar_listo")
    extra_context = {"noindex": True}
