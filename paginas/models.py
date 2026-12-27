from django.db import models
from django.urls import reverse


class AjustesSitio(models.Model):
    """Los textos principales del sitio. Hay una sola fila: la tabla guarda los ajustes de todo el sitio."""

    nombre_sitio = models.CharField("nombre del sitio", max_length=60, default="Cursosia")
    lema = models.CharField("lema", max_length=120, default="Cursos en línea, a tu ritmo")
    texto_inicio = models.TextField(
        "texto de la página de inicio",
        blank=True,
        default="Muy pronto vas a ver aquí el catálogo de cursos.",
    )

    class Meta:
        verbose_name = "ajuste del sitio"
        verbose_name_plural = "ajustes del sitio"

    def __str__(self):
        return self.nombre_sitio

    def get_absolute_url(self):
        return reverse("paginas:inicio")  # el panel muestra el botón «Ver en el sitio»

    def save(self, *args, **kwargs):
        # Una sola fila: guardar siempre escribe en la fila 1. Ojo: un objeto NUEVO reemplaza la fila entera
        # (vuelve a los valores por defecto lo que no le pases); para cambiar un dato usa cargar() y guarda ese.
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def cargar(cls):
        """Devuelve los ajustes; si la tabla está vacía, crea la fila con los valores por defecto."""
        ajustes, _ = cls.objects.get_or_create(pk=1)
        return ajustes


class MensajeContacto(models.Model):
    """Un mensaje que alguien envió desde la página de contacto."""

    nombre = models.CharField("nombre", max_length=80)
    correo = models.EmailField("correo electrónico")
    mensaje = models.TextField("mensaje", max_length=2000)
    creado = models.DateTimeField("recibido el", auto_now_add=True)
    leido = models.BooleanField("leído", default=False)

    class Meta:
        ordering = ["-creado"]
        verbose_name = "mensaje de contacto"
        verbose_name_plural = "mensajes de contacto"

    def __str__(self):
        return f"{self.nombre}: {self.mensaje[:40]}"
