from django.contrib import messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import cache_control

from .apariencia import TIPOS_DE_LOGO, extension_de
from .forms import ContactoForm
from .models import AjustesSitio, Pagina, PreguntaFrecuente, Testimonio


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


@cache_control(public=True, max_age=60 * 60 * 24 * 7)  # la dirección lleva ?v=<código del archivo>: un logo nuevo es otra dirección
def logo(request):
    """El logo del sitio. Es lo ÚNICO de media/ que se publica, y solo por aquí: el resto de media/ sigue sin ninguna ruta."""
    ajustes = AjustesSitio.cargar()
    tipo = TIPOS_DE_LOGO.get(extension_de(ajustes.logo.name)) if ajustes.logo else None
    if tipo is None:
        raise Http404
    try:
        abierto = ajustes.logo.open("rb")
    except FileNotFoundError:
        raise Http404
    return FileResponse(abierto, content_type=tipo)  # el tipo sale de la extensión, que validar_logo ya comparó con el contenido
