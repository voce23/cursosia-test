"""Lo que ven los buscadores y las redes sociales: direcciones completas, descripciones y datos estructurados (docs/SEO.md)."""
import json
from functools import wraps

from django.conf import settings
from django.utils.safestring import mark_safe


def ajustes_de(request):
    """Los ajustes del sitio, leídos de la base UNA sola vez por pedido (la vista y las plantillas los piden los dos)."""
    from .models import AjustesSitio

    if not hasattr(request, "_ajustes_del_sitio"):
        request._ajustes_del_sitio = AjustesSitio.cargar()
    return request._ajustes_del_sitio


def base_url(request):
    """La dirección pública del sitio, sin barra final: la de SITIO_URL, o la que llegó en el pedido si no se configuró."""
    return settings.SITIO_URL or f"{request.scheme}://{request.get_host()}"


def url_absoluta(request, ruta):
    return base_url(request) + ruta


def resumir(texto, limite=160):
    """Un texto largo reducido a una frase para la descripción de una página: sin saltos de línea, cortado en una palabra entera."""
    plano = " ".join((texto or "").split())
    if len(plano) <= limite:
        return plano
    corte = plano[: limite - 1].rsplit(" ", 1)[0] or plano[: limite - 1]
    return corte.rstrip(" ,;:.-") + "…"


def json_ld(dato):
    """El dato como JSON listo para ir dentro de <script type="application/ld+json">.

    Un título que dijera «</script><script>…» cerraría la etiqueta y ejecutaría código: se escapan < > y & como lo hace json_script de Django.
    """
    texto = json.dumps(dato, ensure_ascii=False)
    for caracter, escapado in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026")):
        texto = texto.replace(caracter, escapado)
    return mark_safe(texto)


def datos_de_curso(request, curso, nombre_sitio):
    """Los datos estructurados (schema.org/Course) de la página de un curso. No se dice el precio: la moneda no está definida."""
    datos = {
        "@context": "https://schema.org",
        "@type": "Course",
        "name": curso.titulo,
        "description": curso.resumen,
        "url": url_absoluta(request, curso.get_absolute_url()),
        "inLanguage": "es",
        "provider": {"@type": "Organization", "name": nombre_sitio, "url": base_url(request) + "/"},
    }
    if curso.es_gratis:
        datos["isAccessibleForFree"] = True
    return json_ld(datos)


def sin_indexar(vista):
    """Pide a los buscadores que no guarden esta página (cabecera X-Robots-Tag). La plantilla lo repite con <meta name="robots">."""

    @wraps(vista)
    def envuelta(request, *args, **kwargs):
        respuesta = vista(request, *args, **kwargs)
        respuesta["X-Robots-Tag"] = "noindex, nofollow"
        return respuesta

    return envuelta
