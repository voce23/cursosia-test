from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_POST

from paginas.seo import ajustes_de, datos_de_curso, sin_indexar, url_absoluta

from .acceso import es_de_la_casa, exigir_acceso, inscripcion_de
from .models import Curso, Inscripcion, Leccion, LeccionCompletada, Pedido
from .portadas import portada_para_servir
from .progreso import resumen


def publicados():
    """Los cursos que el público puede ver: los borradores quedan fuera."""
    return Curso.objects.filter(publicado=True)


FILTROS_DE_PRECIO = {"gratis": Q(precio=0), "pago": Q(precio__gt=0)}


def con_totales(cursos):
    """Los cursos con sus lecciones y minutos contados, y su instructor, todo en UNA consulta (la tarjeta del curso los muestra).

    Al unir módulos con lecciones queda una fila por lección: contar y sumar sobre esa unión no repite nada (`distinct` sobraba).
    """
    return cursos.annotate(
        total_lecciones=Count("modulos__lecciones"),
        total_minutos=Coalesce(Sum("modulos__lecciones__minutos"), 0),
    ).select_related("instructor")


def catalogo(request):
    # «?precio=gratis» o «?precio=pago»; cualquier otro valor se ignora y se muestran todos
    filtro = request.GET.get("precio", "")
    if filtro not in FILTROS_DE_PRECIO:
        filtro = ""
    cursos = publicados()
    if filtro:
        cursos = cursos.filter(FILTROS_DE_PRECIO[filtro])
    # con annotate, Django ya no usa el orden del modelo: se pide el orden de forma explícita
    cursos = con_totales(cursos).order_by("titulo")
    return render(request, "cursos/catalogo.html", {"cursos": cursos, "filtro": filtro, "titulo_og": "Cursos"})


@cache_control(public=True, max_age=60 * 60 * 24)  # la dirección lleva ?v=<código del archivo>: una portada nueva es otra dirección
def portada(request, slug):
    """La portada de un curso PUBLICADO, achicada (WebP de 16:9). Es lo único de los cursos en media/ que se publica, y solo por aquí.

    Un borrador, un curso sin portada o un archivo que ya no está en el disco dan 404. Un día de caché (y no una semana como el logo): si el curso
    vuelve a borrador, su imagen no debe seguir saliendo de un caché intermedio por mucho tiempo.
    """
    curso = get_object_or_404(publicados(), slug=slug)
    if not curso.imagen:
        raise Http404
    try:
        datos = portada_para_servir(curso.imagen.name)
    except FileNotFoundError:
        raise Http404
    return HttpResponse(datos, content_type="image/webp")


def detalle(request, slug):
    # un borrador (o una dirección que no existe) da 404; el instructor, los módulos y las lecciones se traen de una vez
    curso = get_object_or_404(publicados().select_related("instructor").prefetch_related("modulos__lecciones"), slug=slug)
    inscripcion = inscripcion_de(request.user, curso)
    hechas = set(inscripcion.completadas.values_list("leccion_id", flat=True)) if inscripcion else set()
    # los totales salen de lo que ya se trajo (sin consultas nuevas): cada módulo con sus lecciones y minutos, y el curso entero
    modulos = list(curso.modulos.all())
    for modulo in modulos:
        lecciones = list(modulo.lecciones.all())
        modulo.total_lecciones = len(lecciones)
        modulo.total_minutos = sum(una.minutos for una in lecciones)
    todas = [una for modulo in modulos for una in modulo.lecciones.all()]
    contexto = {
        "curso": curso,
        "modulos": modulos,
        "total_lecciones": len(todas),
        "total_minutos": sum(una.minutos for una in todas),
        "con_guia_pdf": any(una.guia_pdf for una in todas),
        "con_guia_epub": any(una.guia_epub for una in todas),
        "inscrita": inscripcion is not None,
        "tiene_acceso": inscripcion is not None or es_de_la_casa(request.user, curso),  # solo con acceso las lecciones son enlaces
        "hechas": hechas,
        "titulo_og": curso.titulo,
        "descripcion": curso.resumen,
        # al compartir el curso en redes sale su portada (si la tiene); sin ella, el logo del sitio, como en las demás páginas
        **({"imagen_para_compartir": url_absoluta(request, curso.portada_url), "imagen_de_curso": True} if curso.imagen else {}),
        "datos_estructurados": datos_de_curso(request, curso, ajustes_de(request).nombre_sitio),  # para el buscador: qué es este curso
    }
    if inscripcion:  # el dueño y el instructor miran sin inscripción: no tienen progreso que mostrar
        contexto["progreso"] = resumen(curso, hechas)
    elif not curso.es_gratis and request.user.is_authenticated:  # un curso de pago sin acceso: ¿ya empezó a comprarlo?
        contexto["pedido_abierto"] = Pedido.objects.filter(alumno=request.user, curso=curso, estado__in=Pedido.ABIERTOS).first()
    return render(request, "cursos/detalle.html", contexto)


@require_POST
def inscribirse(request, slug):
    """El botón «Inscribirme» de un curso GRATIS. Un curso de pago no se inscribe solo: lo hace el dueño (o, más adelante, el pago aprobado)."""
    curso = get_object_or_404(publicados(), slug=slug)
    if not request.user.is_authenticated:
        return redirect_to_login(curso.get_absolute_url())  # entra y vuelve a la página del curso, donde está el botón
    if not curso.es_gratis:
        messages.info(request, "Este curso es de pago: no se puede inscribir uno mismo. Abajo te decimos cómo pedir acceso.")
        return redirect(curso.get_absolute_url())
    # get_or_create: un doble clic no duplica (y la restricción única de la base lo garantiza aunque lleguen dos pedidos a la vez)
    _, creada = Inscripcion.objects.get_or_create(alumno=request.user, curso=curso, defaults={"origen": "gratis"})
    if creada:
        messages.success(request, f"Listo: te inscribiste en «{curso.titulo}».")
    return redirect(curso.get_absolute_url())


@sin_indexar
def leccion(request, slug, pk):
    curso = get_object_or_404(publicados(), slug=slug)
    sin_acceso, inscripcion = exigir_acceso(request, curso)
    if sin_acceso:
        return sin_acceso
    # todas las lecciones del curso, en su orden, en UNA consulta: de ahí salen la actual, la anterior y la siguiente
    lecciones = list(Leccion.objects.filter(modulo__curso=curso).select_related("modulo__curso").order_by("modulo__orden", "modulo__id", "orden", "id"))
    lugar = next((i for i, una in enumerate(lecciones) if una.pk == pk), None)
    if lugar is None:  # no existe, o es de otro curso
        raise Http404
    contexto = {
        "curso": curso,
        "leccion": lecciones[lugar],
        "anterior": lecciones[lugar - 1] if lugar > 0 else None,
        "siguiente": lecciones[lugar + 1] if lugar + 1 < len(lecciones) else None,
        "numero": lugar + 1,
        "total": len(lecciones),
        "inscrita": inscripcion is not None,  # el dueño y el instructor entran sin inscripción: su progreso no se guarda
        "noindex": True,  # el contenido del curso es privado: ningún buscador lo guarda
    }
    completadas = set()
    if inscripcion:
        completadas = set(inscripcion.completadas.values_list("leccion_id", flat=True))  # una consulta: todo el avance en este curso
        contexto["completada"] = pk in completadas
        contexto["hechas"] = sum(1 for una in lecciones if una.pk in completadas)
    contexto["indice"] = indice_del_curso(lecciones, pk, completadas)
    return render(request, "cursos/leccion.html", contexto)


def indice_del_curso(lecciones, actual_pk, completadas):
    """El índice que va al lado de la lección: los módulos en orden, cada uno con sus lecciones numeradas como «Lección N de M».

    `lecciones` ya viene ordenada por módulo (una sola consulta, la misma de la página): se agrupa en memoria, sin consultas nuevas.
    """
    indice = []
    for numero, una in enumerate(lecciones, 1):
        if not indice or indice[-1]["modulo"].pk != una.modulo_id:
            indice.append({"modulo": una.modulo, "lecciones": []})
        indice[-1]["lecciones"].append({"leccion": una, "numero": numero, "actual": una.pk == actual_pk, "hecha": una.pk in completadas})
    return indice


@require_POST
def completar(request, slug, pk):
    """Marca o desmarca una lección como completada. El formulario manda `marcar=si` o `marcar=no`: repetirlo no cambia nada (no es un interruptor)."""
    curso = get_object_or_404(publicados(), slug=slug)
    sin_acceso, inscripcion = exigir_acceso(request, curso)
    if sin_acceso:
        return sin_acceso
    leccion = get_object_or_404(Leccion, pk=pk, modulo__curso=curso)
    if inscripcion is None:  # el dueño o el instructor miran sin inscripción
        messages.info(request, "Estás viendo el curso como parte del equipo: tu progreso no se guarda.")
        return redirect(leccion.get_absolute_url())
    marcar = request.POST.get("marcar")
    if marcar == "si":
        LeccionCompletada.objects.get_or_create(inscripcion=inscripcion, leccion=leccion)
    elif marcar == "no":
        LeccionCompletada.objects.filter(inscripcion=inscripcion, leccion=leccion).delete()
    else:
        return HttpResponseBadRequest("Falta decir si se marca o se desmarca.")
    return redirect(leccion.get_absolute_url())


# formato de la dirección → campo de la lección que guarda ese archivo
GUIAS = {"pdf": "guia_pdf", "epub": "guia_epub"}


@login_required
@cache_control(private=True)
def descargar_guia(request, slug, pk, formato):
    """Entrega la guía de una lección como descarga. Solo con acceso al curso (inscrito, instructor del curso o dueño): un anónimo va a entrar y vuelve aquí.

    Los archivos viven en media/, que NO se publica (docs/ARCHIVOS.md): esta es la única puerta. Nunca se arma una ruta
    con lo que llega en la dirección; el archivo se abre por el campo de la lección.
    """
    campo = GUIAS.get(formato)
    if campo is None:
        raise Http404
    curso = get_object_or_404(publicados(), slug=slug)
    sin_acceso, _ = exigir_acceso(request, curso)  # antes de mirar la lección: quien no tiene acceso no averigua qué lecciones tienen guía
    if sin_acceso:
        return sin_acceso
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
