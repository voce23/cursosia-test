from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.utils.text import slugify
from django.views.decorators.cache import cache_control

from paginas.views import textos_del_sitio

from .models import Curso, Leccion


def publicados():
    """Los cursos que el público puede ver: los borradores quedan fuera."""
    return Curso.objects.filter(publicado=True)


def catalogo(request):
    # con annotate, Django ya no usa el orden del modelo: se pide el orden de forma explícita
    cursos = publicados().annotate(total_modulos=Count("modulos")).order_by("titulo")
    return render(request, "cursos/catalogo.html", {**textos_del_sitio(), "cursos": cursos})


def detalle(request, slug):
    # un borrador (o una dirección que no existe) da 404; los módulos y las lecciones se traen de una vez
    curso = get_object_or_404(publicados().prefetch_related("modulos__lecciones"), slug=slug)
    return render(request, "cursos/detalle.html", {**textos_del_sitio(), "curso": curso})


def leccion(request, slug, pk):
    curso = get_object_or_404(publicados(), slug=slug)
    # todas las lecciones del curso, en su orden, en UNA consulta: de ahí salen la actual, la anterior y la siguiente
    lecciones = list(Leccion.objects.filter(modulo__curso=curso).select_related("modulo__curso").order_by("modulo__orden", "modulo__id", "orden", "id"))
    lugar = next((i for i, una in enumerate(lecciones) if una.pk == pk), None)
    if lugar is None:  # no existe, o es de otro curso
        raise Http404
    contexto = {
        **textos_del_sitio(),
        "curso": curso,
        "leccion": lecciones[lugar],
        "anterior": lecciones[lugar - 1] if lugar > 0 else None,
        "siguiente": lecciones[lugar + 1] if lugar + 1 < len(lecciones) else None,
        "numero": lugar + 1,
        "total": len(lecciones),
    }
    return render(request, "cursos/leccion.html", contexto)


# formato de la dirección → campo de la lección que guarda ese archivo
GUIAS = {"pdf": "guia_pdf", "epub": "guia_epub"}


@login_required
@cache_control(private=True)
def descargar_guia(request, slug, pk, formato):
    """Entrega la guía de una lección como descarga. Solo con sesión iniciada: un anónimo va a entrar y vuelve aquí.

    Los archivos viven en media/, que NO se publica (docs/ARCHIVOS.md): esta es la única puerta. Nunca se arma una ruta
    con lo que llega en la dirección; el archivo se abre por el campo de la lección.
    """
    campo = GUIAS.get(formato)
    if campo is None:
        raise Http404
    curso = get_object_or_404(publicados(), slug=slug)
    leccion = get_object_or_404(Leccion, pk=pk, modulo__curso=curso)  # una lección de otro curso da 404
    guia = getattr(leccion, campo)
    if not guia:
        raise Http404
    try:
        abierto = guia.open("rb")
    except FileNotFoundError:  # la ficha existe pero el archivo ya no está en el disco: 404, no un error 500
        raise Http404
    nombre = f"guia-{slugify(leccion.titulo)[:60] or 'leccion'}.{formato}"
    # FileResponse envía el archivo en trozos y lo cierra solo; as_attachment pone Content-Disposition: attachment
    return FileResponse(abierto, as_attachment=True, filename=nombre)
