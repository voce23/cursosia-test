from django.contrib import messages
from django.db import connection
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import cache_control, never_cache
from django.views.decorators.http import require_safe

from cuentas.limites import dicho_para_una_persona, registrar, segundos_de_espera
from cursos.views import con_totales, publicados

from .apariencia import TIPOS_DE_LOGO, extension_de, logo_para_servir
from .correos import avisar_contacto
from .forms import ContactoForm
from .models import AjustesSitio, Pagina, PreguntaFrecuente, Testimonio
from .seo import ajustes_de, resumir, sin_indexar, url_absoluta


def inicio(request):
    contexto = {"testimonios": Testimonio.objects.filter(visible=True)}
    if ajustes_de(request).mostrar_cursos_en_inicio:  # los 5 últimos cursos publicados, con la misma tarjeta del catálogo (el 5.º solo se ve en pantallas muy anchas)
        contexto["cursos_recientes"] = con_totales(publicados()).order_by("-creado", "-id")[:5]
    return render(request, "paginas/inicio.html", contexto)


def pagina(request, slug):
    una = get_object_or_404(Pagina, slug=slug)
    if not una.publicada and not request.user.is_superuser:  # el dueño puede ver el borrador para revisarlo; el público, no
        raise Http404
    contexto = {
        "pagina": una,
        "titulo_og": una.titulo,
        "descripcion": resumir(una.contenido),  # vacía si la página no tiene texto: entonces se usa la del sitio
        "noindex": not una.publicada,  # el borrador que revisa el dueño no se guarda en ningún buscador
    }
    return render(request, "paginas/pagina.html", contexto)


def preguntas(request):
    contexto = {"preguntas": PreguntaFrecuente.objects.filter(visible=True), "titulo_og": "Preguntas frecuentes"}
    return render(request, "paginas/preguntas.html", contexto)


def contacto(request):
    if request.method == "POST":
        formulario = ContactoForm(request.POST)
        if formulario.is_valid():
            espera = segundos_de_espera("contacto", request)
            if espera:  # muchos mensajes seguidos desde la misma conexión (spam): no se guarda y se avisa
                messages.error(request, f"Enviaste varios mensajes seguidos. Espera {dicho_para_una_persona(espera)} para escribir otro.")
                respuesta = render(request, "paginas/contacto.html", {"formulario": formulario, "titulo_og": "Contacto"}, status=429)
                respuesta.headers["Retry-After"] = str(espera)
                return respuesta
            registrar("contacto", request)
            mensaje = formulario.save()
            avisar_contacto(mensaje)  # le avisa al dueño por correo; si el correo falla, el mensaje igual quedó guardado en el panel
            messages.success(request, "¡Gracias! Recibimos tu mensaje.")
            return redirect("paginas:contacto")  # evita que al recargar se envíe dos veces
    else:
        formulario = ContactoForm()
    return render(request, "paginas/contacto.html", {"formulario": formulario, "titulo_og": "Contacto"})


@never_cache
@require_safe
@sin_indexar
def salud(request):
    """El «¿estás vivo?» para un monitor externo (etapa 55; docs/MONITOREO.md): 200 si el sitio atiende y la base de datos responde, 503 si no.

    Sin sesión y sin datos: solo «ok» o «falla» (un monitor público no debe aprender nada del sitio: ni la versión, ni el nombre de la base, ni el error).
    Nunca se guarda en ningún caché (un «ok» viejo escondería una caída).
    """
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # cualquier falla de la base es «falla»: el monitor solo necesita saber que no está bien
        return JsonResponse({"estado": "falla"}, status=503)
    return JsonResponse({"estado": "ok"})


@cache_control(public=True, max_age=60 * 60 * 24 * 7)  # la dirección lleva ?v=<código del archivo>: un logo nuevo es otra dirección
def logo(request):
    """El logo del sitio. Es lo ÚNICO de media/ que se publica, y solo por aquí: el resto de media/ sigue sin ninguna ruta."""
    ajustes = AjustesSitio.cargar()
    tipo = TIPOS_DE_LOGO.get(extension_de(ajustes.logo.name)) if ajustes.logo else None
    if tipo is None:
        raise Http404
    try:
        datos = logo_para_servir(ajustes.logo.name)
    except FileNotFoundError:
        raise Http404
    return HttpResponse(datos, content_type=tipo)  # el tipo sale de la extensión, que validar_logo ya comparó con el contenido


@cache_control(public=True, max_age=60 * 60)
def robots(request):
    """Le dice a los buscadores qué no recorrer (lo privado o sin contenido público) y dónde está el mapa del sitio."""
    lineas = [
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /cuenta/",
        "Disallow: /salir/",
        "Disallow: /cursos/*/leccion/",
        "Disallow: /cursos/*/inscribirse/",
        "Disallow: /cursos/*/comprar/",
        "Disallow: /pedidos/",
        "Disallow: /recuperar/",
        "Disallow: /salud/",
        "",
        f"Sitemap: {url_absoluta(request, reverse('paginas:sitemap'))}",
    ]
    return HttpResponse("\n".join(lineas) + "\n", content_type="text/plain; charset=utf-8")
