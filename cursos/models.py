from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.urls import reverse

from .archivos import ruta_guia, validar_epub, validar_pdf, validar_tamano
from .videos import id_de_youtube


class Curso(models.Model):
    """Un curso del catálogo. Se arma con módulos, y cada módulo con lecciones."""

    titulo = models.CharField("título", max_length=120)
    slug = models.SlugField("dirección corta", max_length=140, unique=True, help_text="Va en la dirección web: solo letras, números y guiones.")
    resumen = models.CharField("resumen", max_length=200, help_text="Una frase para el catálogo.")
    descripcion = models.TextField("descripción", blank=True)
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="instructor", null=True, blank=True, on_delete=models.SET_NULL, related_name="cursos_que_dicta",
        help_text="Quien arma y edita este curso. Un instructor solo ve sus cursos; el dueño los ve todos.",
    )
    precio = models.DecimalField("precio", max_digits=8, decimal_places=2, default=0, validators=[MinValueValidator(0)], help_text="0 significa que el curso es gratis.")
    publicado = models.BooleanField("publicado", default=False, help_text="Un curso sin publicar es un borrador: el público no lo ve.")
    creado = models.DateTimeField("creado el", auto_now_add=True)
    actualizado = models.DateTimeField("actualizado el", auto_now=True)

    class Meta:
        ordering = ["titulo"]
        verbose_name = "curso"
        verbose_name_plural = "cursos"

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("cursos:detalle", args=[self.slug])  # el panel muestra el botón «Ver en el sitio»

    @property
    def es_gratis(self):
        return self.precio == 0


class Inscripcion(models.Model):
    """Una persona inscrita en un curso: es lo que le da acceso a sus lecciones y guías.

    Los cursos gratis se la dan al instante (botón «Inscribirme»); en los de pago la crea el dueño a mano, y más adelante la aprobación del pago.
    """

    ORIGENES = [
        ("gratis", "Gratis (se inscribió sola)"),
        ("manual", "Manual (la hizo el dueño)"),
        ("pago", "Pago aprobado"),
    ]

    alumno = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="alumno", related_name="inscripciones", on_delete=models.CASCADE)
    # PROTECT: un curso con inscritos no se borra por accidente (se perdería quién se inscribió o pagó); primero se quitan sus inscripciones
    curso = models.ForeignKey(Curso, verbose_name="curso", related_name="inscripciones", on_delete=models.PROTECT)
    origen = models.CharField("origen", max_length=10, choices=ORIGENES, default="manual")
    creada = models.DateTimeField("inscrita el", auto_now_add=True)

    class Meta:
        ordering = ["-creada", "-id"]
        verbose_name = "inscripción"
        verbose_name_plural = "inscripciones"
        constraints = [models.UniqueConstraint(fields=["alumno", "curso"], name="una_inscripcion_por_alumno_y_curso")]

    def __str__(self):
        return f"{self.alumno} en {self.curso}"


class LeccionCompletada(models.Model):
    """Una lección que una persona marcó como completada. Cuelga de su inscripción: si la inscripción se borra, su progreso también."""

    inscripcion = models.ForeignKey(Inscripcion, verbose_name="inscripción", related_name="completadas", on_delete=models.CASCADE)
    leccion = models.ForeignKey("Leccion", verbose_name="lección", related_name="completadas", on_delete=models.CASCADE)
    creada = models.DateTimeField("completada el", auto_now_add=True)

    class Meta:
        ordering = ["creada", "id"]
        verbose_name = "lección completada"
        verbose_name_plural = "lecciones completadas"
        constraints = [models.UniqueConstraint(fields=["inscripcion", "leccion"], name="una_marca_por_inscripcion_y_leccion")]

    def __str__(self):
        return f"{self.inscripcion.alumno}: {self.leccion}"


class Modulo(models.Model):
    """Un bloque de un curso: agrupa lecciones del mismo tema (por ejemplo, «Primeros pasos»)."""

    curso = models.ForeignKey(Curso, verbose_name="curso", related_name="modulos", on_delete=models.CASCADE)
    titulo = models.CharField("título", max_length=120)
    orden = models.PositiveSmallIntegerField("orden", default=1, help_text="El 1 sale primero.")

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "módulo"
        verbose_name_plural = "módulos"

    def __str__(self):
        return f"{self.curso}: {self.titulo}"


class Leccion(models.Model):
    """Una clase: su video de YouTube, su texto y sus minutos."""

    modulo = models.ForeignKey(Modulo, verbose_name="módulo", related_name="lecciones", on_delete=models.CASCADE)
    titulo = models.CharField("título", max_length=120)
    orden = models.PositiveSmallIntegerField("orden", default=1, help_text="El 1 sale primero.")
    url_video = models.URLField("enlace del video", blank=True, help_text="El enlace de YouTube (público o no listado).")
    contenido = models.TextField("texto de la lección", blank=True)
    minutos = models.PositiveSmallIntegerField("duración (minutos)", default=0)
    guia_pdf = models.FileField(
        "guía en PDF", upload_to=ruta_guia, max_length=200, blank=True,
        validators=[FileExtensionValidator(["pdf"]), validar_tamano, validar_pdf],
        help_text="Máximo 20 MB. Es privada: el público no la ve por su dirección.",
    )
    guia_epub = models.FileField(
        "guía en EPUB", upload_to=ruta_guia, max_length=200, blank=True,
        validators=[FileExtensionValidator(["epub"]), validar_tamano, validar_epub],
        help_text="Máximo 20 MB. Es privada: el público no la ve por su dirección.",
    )

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "lección"
        verbose_name_plural = "lecciones"

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("cursos:leccion", args=[self.modulo.curso.slug, self.pk])

    @property
    def video_id(self):
        """El identificador del video si el enlace es de YouTube; si no, un texto vacío."""
        return id_de_youtube(self.url_video)
