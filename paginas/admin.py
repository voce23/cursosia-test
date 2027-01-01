from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from .apariencia import avisos_de_contraste
from .correos import reintentar
from .models import AjustesSitio, CorreoSaliente, ItemMenu, MensajeContacto, Pagina, PreguntaFrecuente, Testimonio
from .widgets import LogoActual, QrPrivado


class AjustesSitioForm(forms.ModelForm):
    class Meta:
        model = AjustesSitio
        fields = "__all__"
        widgets = {
            "logo": LogoActual,
            "qr_pago": QrPrivado,
            # el selector de color del navegador: siempre entrega #rrggbb, que es lo único que el sitio acepta
            "color_marca": forms.TextInput(attrs={"type": "color"}),
            "color_fondo": forms.TextInput(attrs={"type": "color"}),
        }


@admin.register(AjustesSitio)
class AjustesSitioAdmin(admin.ModelAdmin):
    """Los ajustes del sitio tienen una sola fila: no se agregan ni se borran, solo se editan."""

    form = AjustesSitioForm

    fieldsets = (
        ("Textos principales", {"fields": ("nombre_sitio", "lema")}),
        ("Página de inicio", {"fields": ("texto_inicio", "mostrar_cursos_en_inicio", "titulo_cursos_inicio")}),
        ("Página de cursos", {"fields": ("texto_catalogo",)}),
        ("Buscadores y redes sociales", {"fields": ("descripcion_sitio",)}),
        ("Cursos de pago", {"fields": ("aviso_curso_de_pago",)}),
        ("Cobro: QR y transferencia", {"fields": ("moneda", "instrucciones_pago", "qr_pago", "datos_transferencia")}),
        ("Correos", {"fields": ("avisos_por_correo", "firma_correos")}),
        ("Apariencia", {"fields": ("logo", "nombre_junto_al_logo", "color_marca", "color_fondo")}),
        ("Contacto y redes (salen en el pie de página)", {"fields": ("correo_contacto", "whatsapp", "facebook", "instagram", "youtube")}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        for aviso in avisos_de_contraste(obj.color_marca, obj.color_fondo):  # no bloquea: avisa
            messages.warning(request, aviso)

    def changelist_view(self, request, extra_context=None):
        # con una sola fila, la lista no sirve de nada: vamos directo a la ficha para editarla (pero antes, el permiso)
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        ajustes = AjustesSitio.cargar()
        return redirect(reverse("admin:paginas_ajustessitio_change", args=[ajustes.pk]))


@admin.register(CorreoSaliente)
class CorreoSalienteAdmin(admin.ModelAdmin):
    """Los correos que el sitio mandó: se leen, se reintentan los que fallaron y se borran los viejos. No se escriben ni se editan aquí.

    Solo el dueño (el grupo Instructor no tiene permisos sobre esto: los correos llevan datos de los alumnos).
    """

    list_display = ("asunto", "destinatario", "tipo", "estado", "intentos", "creado")
    list_filter = ("estado", "tipo")
    search_fields = ("asunto", "destinatario")
    date_hierarchy = "creado"
    actions = ["reintentar_fallidos"]
    fields = ("destinatario", "responder_a", "asunto", "cuerpo", "tipo", "estado", "intentos", "error", "creado", "enviado")
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_reintentar_permission(self, request):
        return request.user.is_superuser

    @admin.action(description="Reintentar los correos que fallaron", permissions=["reintentar"])
    def reintentar_fallidos(self, request, queryset):
        if not request.user.is_superuser:  # el permiso decide si la acción está disponible; al correrla se comprueba otra vez
            raise PermissionDenied
        salieron, siguen = reintentar(queryset)
        if not salieron and not siguen:
            messages.info(request, "Ninguno de los seleccionados había fallado: no se reenvió nada.")
        if salieron:
            messages.success(request, f"{salieron} correo{'s' if salieron != 1 else ''} enviado{'s' if salieron != 1 else ''} esta vez.")
        if siguen:
            messages.warning(request, f"{siguen} siguen fallando: revisa el error en cada uno (el servidor de correo del servidor).")


@admin.register(MensajeContacto)
class MensajeContactoAdmin(admin.ModelAdmin):
    """Los mensajes de contacto: se leen y se marcan como leídos, pero no se escriben aquí."""

    list_display = ("nombre", "correo", "creado", "leido")
    list_filter = ("leido",)
    search_fields = ("nombre", "correo", "mensaje")
    readonly_fields = ("nombre", "correo", "mensaje", "creado")

    def has_add_permission(self, request):
        return False


@admin.register(Pagina)
class PaginaAdmin(admin.ModelAdmin):
    """Las páginas de texto del sitio: quiénes somos, términos, privacidad… Se ven en /p/<dirección corta>/."""

    list_display = ("titulo", "slug", "publicada", "por_completar", "en_pie", "actualizada")
    list_filter = ("publicada", "en_pie")
    search_fields = ("titulo", "contenido")
    prepopulated_fields = {"slug": ("titulo",)}  # el panel escribe la dirección corta mientras escribes el título

    @admin.display(description="por completar")
    def por_completar(self, pagina):
        faltan = pagina.partes_por_completar
        return f"{faltan} parte{'s' if faltan != 1 else ''}" if faltan else "—"


@admin.register(ItemMenu)
class ItemMenuAdmin(admin.ModelAdmin):
    """El menú de arriba. El orden y si se ve se cambian directo en la lista, sin abrir cada elemento."""

    list_display = ("etiqueta", "destino", "pagina", "orden", "visible")
    list_editable = ("orden", "visible")
    list_filter = ("visible",)


@admin.register(PreguntaFrecuente)
class PreguntaFrecuenteAdmin(admin.ModelAdmin):
    list_display = ("pregunta", "orden", "visible")
    list_editable = ("orden", "visible")
    search_fields = ("pregunta", "respuesta")


@admin.register(Testimonio)
class TestimonioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "detalle", "orden", "visible")
    list_editable = ("orden", "visible")
    search_fields = ("nombre", "texto")
