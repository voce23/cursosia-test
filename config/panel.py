"""El panel de administración con el nombre del sitio y el rol de quien entra (dueño o instructor)."""
from django.contrib import admin
from django.contrib.admin.apps import AdminConfig
from django.core.exceptions import PermissionDenied
from django.template.response import TemplateResponse
from django.urls import path

from . import estado


class PanelSite(admin.AdminSite):
    index_title = "Qué quieres administrar"
    index_template = "admin/inicio_del_panel.html"  # la portada del panel, con el resumen de «Estado del sitio» para el dueño

    def get_urls(self):
        # antes que las de Django: su última ruta atrapa cualquier dirección
        return [path("estado/", self.admin_view(self.estado), name="estado")] + super().get_urls()

    def estado(self, request):
        """«Estado del sitio» (config/estado.py): solo el dueño (los instructores no ven pagos ni la configuración del servidor)."""
        if not request.user.is_superuser:
            raise PermissionDenied
        contexto = {**self.each_context(request), "title": "Estado del sitio", "pendientes": estado.pendientes(), "lista": estado.lista_de_lanzamiento()}
        return TemplateResponse(request, "admin/estado_del_sitio.html", contexto)

    def index(self, request, extra_context=None):
        extra = dict(extra_context or {})
        if request.user.is_superuser:
            extra["resumen_estado"] = estado.resumen_corto()
        return super().index(request, extra)

    def each_context(self, request):
        from paginas.models import AjustesSitio

        contexto = super().each_context(request)
        nombre = AjustesSitio.cargar().nombre_sitio
        if not request.user.is_authenticated:
            rol = "panel"  # la página de entrada: todavía no se sabe quién es
        elif request.user.is_superuser:
            rol = "panel del dueño"
        else:
            rol = "panel del instructor"
        contexto["site_header"] = f"{nombre} · {rol}"
        contexto["site_title"] = f"Panel de {nombre}"
        return contexto


class PanelAdminConfig(AdminConfig):
    """Le dice a Django que use `PanelSite` como el panel (en INSTALLED_APPS, en lugar de django.contrib.admin)."""

    default_site = "config.panel.PanelSite"
