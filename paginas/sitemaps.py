"""El mapa del sitio (/sitemap.xml): solo lo que cualquiera puede ver. Nunca borradores ni lecciones."""
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from cursos.models import Curso

from .models import Pagina, PreguntaFrecuente


class _ConLaDireccionDelSitio(Sitemap):
    """Si hay SITIO_URL, las direcciones del mapa salen con ella (https y el dominio real) y no con las del pedido."""

    def get_protocol(self, protocol=None):
        return urlsplit(settings.SITIO_URL).scheme if settings.SITIO_URL else super().get_protocol(protocol)

    def get_domain(self, site=None):
        return urlsplit(settings.SITIO_URL).netloc if settings.SITIO_URL else super().get_domain(site)


class PaginasFijas(_ConLaDireccionDelSitio):
    def items(self):
        nombres = ["paginas:inicio", "cursos:catalogo", "paginas:contacto"]
        if PreguntaFrecuente.objects.filter(visible=True).exists():  # una página de preguntas vacía no le sirve a nadie
            nombres.append("paginas:preguntas")
        return nombres

    def location(self, nombre):
        return reverse(nombre)

    def priority(self, nombre):
        return 1.0 if nombre == "paginas:inicio" else 0.6


class Cursos(_ConLaDireccionDelSitio):
    priority = 0.8

    def items(self):
        return Curso.objects.filter(publicado=True).order_by("titulo")

    def lastmod(self, curso):
        return curso.actualizado


class Paginas(_ConLaDireccionDelSitio):
    priority = 0.5

    def items(self):
        return Pagina.objects.filter(publicada=True).order_by("titulo")

    def lastmod(self, pagina):
        return pagina.actualizada


MAPAS = {"fijas": PaginasFijas, "cursos": Cursos, "paginas": Paginas}
