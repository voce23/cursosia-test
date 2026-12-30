from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Usuario(AbstractUser):
    """Usuario de Cursosia. Hoy es igual al de Django; así se puede ampliar sin rehacer la base."""

    acepto_terminos_el = models.DateTimeField(
        "aceptó los términos el", null=True, blank=True, editable=False,
        help_text="Cuándo marcó la casilla al crear su cuenta. Vacío en las cuentas anteriores a los textos legales y en las que creó el dueño.",
    )

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"


class Intento(models.Model):
    """Un intento que cuenta para el límite de intentos (cuentas/limites.py, docs/SEGURIDAD.md): un fallo al entrar, un correo pedido para recuperar
    la contraseña, una cuenta creada o un mensaje de contacto. Se borran solos a las 24 horas.

    No guarda lo que la persona escribió (más de una persona pega su contraseña en el cuadro del usuario): solo su huella, que sirve para contar.
    """

    ACCIONES = [
        ("entrar", "Entrar (contraseña equivocada)"),
        ("recuperar", "Pedir recuperar la contraseña"),
        ("registro", "Crear una cuenta"),
        ("contacto", "Enviar un mensaje de contacto"),
    ]

    accion = models.CharField("qué intentó", max_length=20, choices=ACCIONES)
    clave = models.CharField("huella del usuario o correo", max_length=64, blank=True)
    ip = models.GenericIPAddressField("IP", null=True, blank=True, help_text="Desde dónde. Una IPv6 se guarda por su bloque /64. Vacía si no se pudo saber.")
    creado = models.DateTimeField("cuándo", default=timezone.now)

    class Meta:
        verbose_name = "intento"
        verbose_name_plural = "intentos (límite de abuso)"
        ordering = ["-creado"]
        indexes = [
            models.Index(fields=["accion", "clave", "creado"], name="intento_por_clave"),
            models.Index(fields=["accion", "ip", "creado"], name="intento_por_ip"),
            models.Index(fields=["creado"], name="intento_por_fecha"),
        ]

    def __str__(self):
        return f"{self.get_accion_display()} · {self.ip or 'IP desconocida'} · {self.creado:%d/%m %H:%M}"
