from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from paginas.views import textos_del_sitio

from .forms import RegistroForm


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
    return render(request, "cuentas/registro.html", {**textos_del_sitio(), "formulario": formulario})


@login_required
def mi_cuenta(request):
    return render(request, "cuentas/mi_cuenta.html", textos_del_sitio())
