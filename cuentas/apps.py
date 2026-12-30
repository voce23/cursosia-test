from django.apps import AppConfig


class CuentasConfig(AppConfig):
    name = 'cuentas'
    verbose_name = "Cuentas y usuarios"

    def ready(self):
        from . import signals  # noqa: F401  (conecta los avisos del límite de intentos)
