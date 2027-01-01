from django.contrib.admin.widgets import AdminFileWidget


class PortadaActual(AdminFileWidget):
    """El campo de la portada en el panel: muestra la portada que hay ahora (por la vista pública de la portada, no por /media/, que no se publica)."""

    template_name = "cursos/widgets/portada_actual.html"


class ArchivoPrivado(AdminFileWidget):
    """El campo de archivo del panel, pero sin el enlace «Actualmente»: un archivo privado no se abre por su dirección."""

    template_name = "cursos/widgets/archivo_privado.html"
