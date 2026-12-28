from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ContactoForm
from .models import Pagina, PreguntaFrecuente, Testimonio


def inicio(request):
    return render(request, "paginas/inicio.html", {"testimonios": Testimonio.objects.filter(visible=True)})


def pagina(request, slug):
    una = get_object_or_404(Pagina, slug=slug)
    if not una.publicada and not request.user.is_superuser:  # el dueño puede ver el borrador para revisarlo; el público, no
        raise Http404
    return render(request, "paginas/pagina.html", {"pagina": una})


def preguntas(request):
    return render(request, "paginas/preguntas.html", {"preguntas": PreguntaFrecuente.objects.filter(visible=True)})


def contacto(request):
    if request.method == "POST":
        formulario = ContactoForm(request.POST)
        if formulario.is_valid():
            formulario.save()
            messages.success(request, "¡Gracias! Recibimos tu mensaje.")
            return redirect("paginas:contacto")  # evita que al recargar se envíe dos veces
    else:
        formulario = ContactoForm()
    return render(request, "paginas/contacto.html", {"formulario": formulario})
