from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Usuario de Cursosia. Hoy es igual al de Django; así se puede ampliar sin rehacer la base."""

    acepto_terminos_el = models.DateTimeField(
        "aceptó los términos el", null=True, blank=True, editable=False,
        help_text="Cuándo marcó la casilla al crear su cuenta. Vacío en las cuentas anteriores a los textos legales y en las que creó el dueño.",
    )

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
