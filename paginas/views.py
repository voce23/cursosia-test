from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactoForm
from .models import AjustesSitio


def textos_del_sitio():
    """Los textos de la tabla de ajustes, listos para las plantillas."""
    ajustes = AjustesSitio.cargar()
    return {
        "nombre_sitio": ajustes.nombre_sitio,
        "lema": ajustes.lema,
        "texto_inicio": ajustes.texto_inicio,
    }


def inicio(request):
    return render(request, "paginas/inicio.html", textos_del_sitio())


def acerca(request):
    return render(request, "paginas/acerca.html", textos_del_sitio())


def contacto(request):
    if request.method == "POST":
        formulario = ContactoForm(request.POST)
        if formulario.is_valid():
            formulario.save()
            messages.success(request, "¡Gracias! Recibimos tu mensaje.")
            return redirect("paginas:contacto")  # evita que al recargar se envíe dos veces
    else:
        formulario = ContactoForm()
    return render(request, "paginas/contacto.html", {**textos_del_sitio(), "formulario": formulario})
