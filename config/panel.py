"""El panel de administración con el nombre del sitio y el rol de quien entra (dueño o instructor)."""
from django.contrib import admin
from django.contrib.admin.apps import AdminConfig


class PanelSite(admin.AdminSite):
    index_title = "Qué quieres administrar"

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
