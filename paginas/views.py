from django.shortcuts import render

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
