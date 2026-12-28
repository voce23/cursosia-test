from .models import AjustesSitio, ItemMenu, Pagina


def sitio(request):
    """Lo que todas las páginas necesitan: los textos del sitio, el menú y el pie. Así ninguna vista lo repite.

    Son tres consultas pequeñas por página: los ajustes, el menú (con su página) y las páginas del pie.
    """
    ajustes = AjustesSitio.cargar()
    menu = [item for item in ItemMenu.objects.filter(visible=True).select_related("pagina") if item.se_muestra]
    return {
        "ajustes": ajustes,
        "nombre_sitio": ajustes.nombre_sitio,
        "lema": ajustes.lema,
        "texto_inicio": ajustes.texto_inicio,
        "menu": menu,
        "paginas_del_pie": Pagina.objects.filter(publicada=True, en_pie=True),
    }
