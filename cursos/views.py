from django.db.models import Count
from django.shortcuts import get_object_or_404, render

from paginas.views import textos_del_sitio

from .models import Curso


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
