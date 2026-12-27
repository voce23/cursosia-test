from django.contrib.auth.models import AbstractUser


class Usuario(AbstractUser):
    """Usuario de Cursosia. Hoy es igual al de Django; así se puede ampliar sin rehacer la base."""

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
