from django import forms
from django.contrib import admin, messages
from django.contrib.admin.models import ADDITION, CHANGE, LogEntry
from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Count
from django.http import Http404
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.formats import localize
from django.utils.html import format_html

from paginas.correos import base_de

from .importar import MAXIMO_DE_LINEAS, analizar, importar
from .models import Curso, Inscripcion, Leccion, LeccionCompletada, Modulo, Pedido
from .pagos import PagoError, aprobar, rechazar
from .widgets import ArchivoPrivado, PortadaActual


class ModuloInline(admin.TabularInline):
    model = Modulo
    extra = 1
    show_change_link = True  # el enlace «Cambiar» lleva a la ficha del módulo, donde se agregan sus lecciones


class LeccionInline(admin.StackedInline):
    model = Leccion
    extra = 1
    formfield_overrides = {models.FileField: {"widget": ArchivoPrivado}}  # las guías son privadas: sin enlace hacia /media/


def _es_dueno(request):
    """El dueño es el superusuario: ve y cambia todo. Cualquier otro miembro del equipo (un instructor) solo ve lo suyo."""
    return request.user.is_superuser


class SoloLoSuyo:
    """Para un instructor, el panel solo muestra y deja tocar sus cursos (y lo que cuelga de ellos).

    Dos capas, por si una falla: la lista (`get_queryset`) no trae lo ajeno, y cada permiso (`has_*_permission`) lo vuelve a negar
    aunque alguien escriba la dirección de un objeto ajeno a mano.
    """

    def _curso_de(self, obj):  # cada panel dice cuál es el curso de su objeto
        raise NotImplementedError

    def _es_suyo(self, request, obj):
        return obj is None or _es_dueno(request) or self._curso_de(obj).instructor_id == request.user.pk

    def has_view_permission(self, request, obj=None):
        return super().has_view_permission(request, obj) and self._es_suyo(request, obj)

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and self._es_suyo(request, obj)

    def has_delete_permission(self, request, obj=None):
        return super().has_delete_permission(request, obj) and self._es_suyo(request, obj)


@admin.register(Curso)
class CursoAdmin(SoloLoSuyo, admin.ModelAdmin):
    list_display = ("titulo", "instructor", "precio", "publicado", "inscritos", "actualizado")
    search_fields = ("titulo", "resumen")
    prepopulated_fields = {"slug": ("titulo",)}  # el panel escribe la dirección corta mientras escribes el título
    inlines = [ModuloInline]
    formfield_overrides = {models.ImageField: {"widget": PortadaActual}}  # la portada se ve por su vista pública, sin enlace a /media/

    def _curso_de(self, curso):
        return curso

    def get_queryset(self, request):
        cursos = super().get_queryset(request).annotate(total_inscritos=Count("inscripciones"))  # una consulta para toda la lista
        return cursos if _es_dueno(request) else cursos.filter(instructor=request.user)

    @admin.display(description="inscritos", ordering="total_inscritos")
    def inscritos(self, curso):
        return curso.total_inscritos

    def get_list_filter(self, request):
        return ("publicado", "instructor") if _es_dueno(request) else ("publicado",)

    def get_readonly_fields(self, request, obj=None):
        # publicar, poner precio y cambiar de instructor lo decide el dueño; el instructor edita el contenido
        return super().get_readonly_fields(request, obj) if _es_dueno(request) else ("publicado", "precio", "instructor")

    def save_model(self, request, obj, form, change):
        if not change and obj.instructor_id is None and not _es_dueno(request):
            obj.instructor = request.user  # el curso que crea un instructor queda a su nombre
        super().save_model(request, obj, form, change)


@admin.register(Modulo)
class ModuloAdmin(SoloLoSuyo, admin.ModelAdmin):
    list_display = ("titulo", "curso", "orden")
    search_fields = ("titulo",)
    inlines = [LeccionInline]
    change_form_template = "admin/cursos/modulo/change_form.html"  # le agrega el botón «Importar lecciones»

    def _curso_de(self, modulo):
        return modulo.curso

    def _puede_importar(self, request, modulo):
        """Quien puede cambiar este módulo (el dueño o el instructor de su curso) y agregar lecciones."""
        return self.has_change_permission(request, modulo) and request.user.has_perm("cursos.add_leccion")

    def change_view(self, request, object_id, form_url="", extra_context=None):
        modulo = self.get_object(request, object_id)
        contexto = {**(extra_context or {}), "puede_importar": modulo is not None and self._puede_importar(request, modulo)}
        return super().change_view(request, object_id, form_url, contexto)

    def get_urls(self):
        # antes que las de Django: «<id>/» también atraparía «<id>/importar/»
        propias = [path("<path:object_id>/importar/", self.admin_site.admin_view(self.importar_lecciones), name="cursos_modulo_importar")]
        return propias + super().get_urls()

    def importar_lecciones(self, request, object_id):
        modulo = self.get_object(request, object_id)  # para un instructor, un módulo ajeno «no existe»
        if modulo is None:
            raise Http404
        if not self._puede_importar(request, modulo):
            raise PermissionDenied
        texto = request.POST.get("texto", "")
        resultado = None
        if request.method == "POST":
            if request.POST.get("accion") == "importar":
                creadas, resultado = importar(modulo, texto)
                if creadas:
                    LogEntry.objects.log_actions(
                        request.user.pk, creadas, ADDITION, f"Importada desde una lista (módulo «{modulo.titulo}»).", single_object=False
                    )
                    extras = [f"{len(cantidad)} {palabra}" for cantidad, palabra in ((resultado.repetidas, "omitidas por repetidas"), (resultado.errores, "con error"))
                              if cantidad]
                    detalle = f" ({', '.join(extras)})" if extras else ""
                    messages.success(request, f"Se importaron {len(creadas)} lecciones{detalle}." if len(creadas) != 1 else f"Se importó 1 lección{detalle}.")
                    return redirect(reverse("admin:cursos_modulo_change", args=[modulo.pk]))
                messages.warning(request, "No se creó ninguna lección.")
            else:
                resultado = analizar(texto, modulo)
        contexto = {
            **self.admin_site.each_context(request),
            "title": f"Importar lecciones en «{modulo.titulo}»",
            "opts": self.model._meta,
            "original": modulo,
            "texto": texto,
            "resultado": resultado,
            "maximo_de_lineas": MAXIMO_DE_LINEAS,
        }
        return TemplateResponse(request, "admin/cursos/modulo/importar.html", contexto)

    def get_queryset(self, request):
        modulos = super().get_queryset(request)
        return modulos if _es_dueno(request) else modulos.filter(curso__instructor=request.user)

    def get_list_filter(self, request):
        return ("curso",) if _es_dueno(request) else ()  # el filtro listaría los títulos de cursos ajenos

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "curso" and not _es_dueno(request):
            kwargs["queryset"] = Curso.objects.filter(instructor=request.user)  # un módulo solo se agrega a un curso propio
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class LeccionCompletadaInline(admin.TabularInline):
    """Las lecciones que esta persona ya completó. Solo se leen o se quitan (para reiniciar su avance): marcarlas es cosa de ella."""

    model = LeccionCompletada
    extra = 0
    fields = ("leccion", "creada")
    readonly_fields = ("leccion", "creada")
    can_delete = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    """Quién está inscrito en qué curso. Solo el dueño (el grupo Instructor no tiene permisos sobre esto).

    Así se da acceso a mano a un curso de pago: «Agregar inscripción», elegir la persona y el curso. Quitarla le quita el acceso.
    """

    list_display = ("alumno", "curso", "origen", "progreso", "creada")
    list_filter = ("origen", "curso")
    search_fields = ("alumno__username", "alumno__email", "curso__titulo")
    autocomplete_fields = ("alumno", "curso")
    list_select_related = ("alumno", "curso")  # sin una consulta por fila para mostrar el nombre del alumno y del curso
    date_hierarchy = "creada"

    def get_inlines(self, request, obj):
        return [LeccionCompletadaInline] if obj else []  # al crear una inscripción todavía no hay avance que mostrar

    def get_queryset(self, request):
        # el avance de cada fila se cuenta en la misma consulta (distinct: las dos uniones no se multiplican entre sí)
        return super().get_queryset(request).annotate(
            total_lecciones=Count("curso__modulos__lecciones", distinct=True), lecciones_hechas=Count("completadas", distinct=True)
        )

    @admin.display(description="progreso")
    def progreso(self, inscripcion):
        return f"{inscripcion.lecciones_hechas} de {inscripcion.total_lecciones}"


class PedidoRevisionForm(forms.ModelForm):
    """Lo ÚNICO que se edita en la ficha de un pedido: la decisión (aprobar o rechazar) y, al rechazar, el motivo.

    Nada se guarda por el camino normal del formulario: `save_model` llama a `aprobar` o `rechazar` (cursos/pagos.py), que bloquean
    el pedido y hacen todo en una transacción. Así el dinero, el alumno y el curso no se pueden alterar desde aquí.
    """

    DECISIONES = [
        ("", "No cambiar nada"),
        ("aprobar", "Aprobar: la persona queda inscrita en el curso"),
        ("rechazar", "Rechazar: escribe abajo el motivo, que la persona va a leer"),
    ]
    decision = forms.ChoiceField(label="decisión", choices=DECISIONES, required=False)

    class Meta:
        model = Pedido
        fields = ("motivo_rechazo",)

    def clean(self):
        datos = super().clean()
        if datos.get("decision") == "rechazar":  # los errores que se saben de antemano se muestran en el formulario, no después de «guardar»
            estado = self.instance.estado
            if estado == "aprobado":
                raise forms.ValidationError("Este pedido ya está aprobado: no se rechaza. Para quitarle el acceso, borra su inscripción en «Inscripciones».")
            if estado == "pendiente":
                raise forms.ValidationError("Todavía no subió comprobante: no hay nada que rechazar.")
            if not " ".join((datos.get("motivo_rechazo") or "").split()):
                self.add_error("motivo_rechazo", "Escribe el motivo: la persona lo lee para saber qué corregir.")
        return datos


@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    """Las compras de cursos de pago. Solo el dueño (el grupo Instructor no tiene permisos sobre esto: es dinero de los alumnos).

    Aquí se ve quién pidió qué, cuánto, y su comprobante, y se APRUEBA o se RECHAZA: desde la ficha (con motivo) o, para aprobar
    varios, con la acción de la lista. Aprobar inscribe a la persona; hacerlo dos veces no duplica nada. Los datos del pedido no se
    agregan, editan ni borran a mano: el dinero no se escribe a mano (para dar acceso sin pago está «Inscripciones»).
    """

    form = PedidoRevisionForm
    list_display = ("referencia", "alumno", "curso", "monto_con_moneda", "estado", "comprobante_subido", "revisado", "creado")
    list_filter = ("estado", "curso")
    search_fields = ("alumno__username", "alumno__email", "curso__titulo")
    list_select_related = ("alumno", "curso")  # sin una consulta por fila para mostrar el nombre del alumno y del curso
    date_hierarchy = "creado"
    actions = ["aprobar_pedidos"]
    fields = (
        "referencia", "alumno", "curso", "monto_con_moneda", "estado", "ver_comprobante", "comprobante_subido",
        "revisado", "revisado_por", "creado", "decision", "motivo_rechazo",
    )
    readonly_fields = (
        "referencia", "alumno", "curso", "monto_con_moneda", "estado", "ver_comprobante", "comprobante_subido", "revisado", "revisado_por", "creado",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser  # solo el dueño decide sobre el dinero

    def has_aprobar_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="pedido")
    def referencia(self, pedido):
        return pedido.referencia

    @admin.display(description="monto", ordering="monto")
    def monto_con_moneda(self, pedido):
        return f"{localize(pedido.monto)} {pedido.moneda}"  # con coma decimal, igual que lo ve el alumno

    @admin.display(description="comprobante")
    def ver_comprobante(self, pedido):
        if not pedido.comprobante:
            return "Todavía no subió comprobante."
        # la dirección protegida (solo el dueño y el alumno); el archivo en media/ no se abre por su ruta
        return format_html('<a href="{}" target="_blank" rel="noopener">Ver el comprobante</a>', reverse("cursos:pedido_comprobante", args=[pedido.pk]))

    def save_model(self, request, obj, form, change):
        decision = form.cleaned_data.get("decision")
        if not decision:
            return  # sin decisión no se guarda NADA (ni siquiera el motivo): el formulario no es un camino para editar el pedido
        if not request.user.is_superuser:
            raise PermissionDenied
        try:
            if decision == "aprobar":
                pedido, cambio = aprobar(obj.pk, request.user, base=base_de(request))
                if cambio:
                    texto = f"Pedido {pedido.referencia} aprobado: {pedido.alumno} quedó inscrito en «{pedido.curso}»."
                else:
                    texto = f"El pedido {pedido.referencia} ya estaba aprobado: no se cambió nada."
            else:
                pedido, cambio = rechazar(obj.pk, request.user, form.cleaned_data["motivo_rechazo"], base=base_de(request))
                texto = f"Pedido {pedido.referencia} rechazado." if cambio else f"El pedido {pedido.referencia} ya estaba rechazado: no se cambió nada."
        except PagoError as error:  # solo si el estado cambió entre abrir la ficha y guardar
            messages.error(request, str(error))
            return
        if cambio:
            LogEntry.objects.log_actions(request.user.pk, [pedido], CHANGE, "Aprobado." if decision == "aprobar" else f"Rechazado: {pedido.motivo_rechazo}")
        messages.success(request, texto)

    @admin.action(description="Aprobar los pedidos seleccionados (inscribe a las personas)", permissions=["aprobar"])
    def aprobar_pedidos(self, request, queryset):
        if not request.user.is_superuser:  # la documentación habla de que la acción «está disponible», no de que se vuelva a comprobar al correrla
            raise PermissionDenied
        aprobados, ya_estaban = [], 0
        for pk in queryset.values_list("pk", flat=True):
            pedido, cambio = aprobar(pk, request.user, base=base_de(request))
            if cambio:
                aprobados.append(pedido)
            else:
                ya_estaban += 1
        if aprobados:
            LogEntry.objects.log_actions(request.user.pk, aprobados, CHANGE, "Aprobado desde la lista de pedidos.", single_object=False)
            messages.success(request, f"{len(aprobados)} pedido{'s' if len(aprobados) != 1 else ''} aprobado{'s' if len(aprobados) != 1 else ''}: las personas ya están inscritas.")
        if ya_estaban:
            messages.info(request, f"{ya_estaban} ya {'estaban aprobados' if ya_estaban != 1 else 'estaba aprobado'}: no se cambió nada.")
