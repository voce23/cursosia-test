from django.shortcuts import render


def inicio(request):
    contexto = {"nombre_sitio": "Cursosia", "lema": "Cursos en línea, a tu ritmo"}
    return render(request, "paginas/inicio.html", contexto)


def acerca(request):
    return render(request, "paginas/acerca.html", {"nombre_sitio": "Cursosia"})
