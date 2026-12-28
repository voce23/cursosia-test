from django.contrib.admin.widgets import AdminFileWidget


class LogoActual(AdminFileWidget):
    """El campo del logo en el panel: muestra el logo que hay ahora (por la vista pública /logo/, no por /media/, que no se publica)."""

    template_name = "paginas/widgets/logo_actual.html"
