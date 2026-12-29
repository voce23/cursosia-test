from django.contrib.admin.widgets import AdminFileWidget


class LogoActual(AdminFileWidget):
    """El campo del logo en el panel: muestra el logo que hay ahora (por la vista pública /logo/, no por /media/, que no se publica)."""

    template_name = "paginas/widgets/logo_actual.html"


class QrPrivado(AdminFileWidget):
    """El campo del QR de cobro en el panel, sin enlace: se ve solo dentro del pedido de cada alumno, nunca por /media/."""

    template_name = "cursos/widgets/archivo_privado.html"
