from django.contrib.staticfiles.storage import ManifestStaticFilesStorage


class EstaticosConHuella(ManifestStaticFilesStorage):
    """Cada estático se publica con una «huella» en su nombre (estilos.3f9a1c7b2d4e.css).

    Si el archivo cambia, la huella cambia: el navegador pide el nuevo y nunca muestra una copia vieja.
    Sin `collectstatic` (en desarrollo y en las pruebas) todavía no hay huellas: se usa el nombre normal, sin error.
    """

    manifest_strict = False

    def stored_name(self, name):
        try:
            return super().stored_name(name)
        except ValueError:  # el archivo aún no se publicó con collectstatic
            return name
