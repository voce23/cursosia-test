from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, render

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
