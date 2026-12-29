from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from .apariencia import avisos_de_contraste
from .models import AjustesSitio, ItemMenu, MensajeContacto, Pagina, PreguntaFrecuente, Testimonio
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
        ("Página de inicio", {"fields": ("texto_inicio",)}),
        ("Buscadores y redes sociales", {"fields": ("descripcion_sitio",)}),
        ("Cursos de pago", {"fields": ("aviso_curso_de_pago",)}),
        ("Cobro: QR y transferencia", {"fields": ("moneda", "instrucciones_pago", "qr_pago", "datos_transferencia")}),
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

    list_display = ("titulo", "slug", "publicada", "en_pie", "actualizada")
    list_filter = ("publicada", "en_pie")
    search_fields = ("titulo", "contenido")
    prepopulated_fields = {"slug": ("titulo",)}  # el panel escribe la dirección corta mientras escribes el título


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
