from .apariencia import COLOR_FONDO_POR_DEFECTO, COLOR_MARCA_POR_DEFECTO, color_o_defecto, color_sobre
from .models import AjustesSitio, ItemMenu, Pagina


def es_actual(item, ruta):
    """¿Este elemento del menú es la página donde está la persona? El inicio solo cuenta en «/»; los demás, también en lo que cuelga de ellos
    (el catálogo cuenta dentro de un curso y de sus lecciones). Un enlace a otro sitio nunca es la página actual."""
    if item.destino == "externo":
        return False
    direccion = item.url
    return ruta == "/" if direccion == "/" else ruta.startswith(direccion)


def sitio(request):
    """Lo que todas las páginas necesitan: los textos del sitio, el menú y el pie. Así ninguna vista lo repite.

    Son tres consultas pequeñas por página: los ajustes, el menú (con su página) y las páginas del pie.
    """
    ajustes = AjustesSitio.cargar()
    marca = color_o_defecto(ajustes.color_marca, COLOR_MARCA_POR_DEFECTO)  # un color mal escrito en la base nunca llega al CSS
    menu = [item for item in ItemMenu.objects.filter(visible=True).select_related("pagina") if item.se_muestra]
    for item in menu:
        item.actual = es_actual(item, request.path)  # el menú marca con aria-current la página donde estás
    return {
        "ajustes": ajustes,
        "nombre_sitio": ajustes.nombre_sitio,
        "lema": ajustes.lema,
        "texto_inicio": ajustes.texto_inicio,
        "color_marca": marca,
        "color_fondo": color_o_defecto(ajustes.color_fondo, COLOR_FONDO_POR_DEFECTO),
        "color_sobre_marca": color_sobre(marca),  # el texto de los botones: blanco u oscuro, el que se lea mejor
        "menu": menu,
        "paginas_del_pie": Pagina.objects.filter(publicada=True, en_pie=True),
    }
