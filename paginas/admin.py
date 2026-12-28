from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from .models import AjustesSitio, MensajeContacto

admin.site.site_header = "Cursosia · panel del dueño"
admin.site.site_title = "Panel de Cursosia"
admin.site.index_title = "Qué quieres administrar"


@admin.register(AjustesSitio)
class AjustesSitioAdmin(admin.ModelAdmin):
    """Los ajustes del sitio tienen una sola fila: no se agregan ni se borran, solo se editan."""

    fieldsets = (
        ("Textos principales", {"fields": ("nombre_sitio", "lema")}),
        ("Página de inicio", {"fields": ("texto_inicio",)}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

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
