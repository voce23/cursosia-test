from pathlib import PurePosixPath

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.urls import reverse

from .archivos import ruta_guia, validar_epub, validar_pdf, validar_tamano
from .comprobantes import ruta_comprobante, validar_comprobante
from .portadas import VARIANTES_SIN_IMAGEN, iniciales_de, ruta_portada, validar_portada
from .videos import id_de_youtube


class Curso(models.Model):
    """Un curso del catálogo. Se arma con módulos, y cada módulo con lecciones."""

    titulo = models.CharField("título", max_length=120)
    slug = models.SlugField("dirección corta", max_length=140, unique=True, help_text="Va en la dirección web: solo letras, números y guiones.")
    resumen = models.CharField("resumen", max_length=200, help_text="Una frase para el catálogo.")
    descripcion = models.TextField("descripción", blank=True)
    lo_que_aprenderas = models.TextField(
        "lo que aprenderás", blank=True,
        help_text="Un punto por línea; sale como una lista con marcas en la página del curso. Si lo dejas vacío, esa parte no se muestra.",
    )
    requisitos = models.TextField(
        "requisitos", blank=True,
        help_text="Un punto por línea (por ejemplo: «Una computadora con internet»). Si lo dejas vacío, esa parte no se muestra.",
    )
    instructor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="instructor", null=True, blank=True, on_delete=models.SET_NULL, related_name="cursos_que_dicta",
        help_text="Quien arma y edita este curso. Un instructor solo ve sus cursos; el dueño los ve todos.",
    )
    imagen = models.ImageField(
        "portada", upload_to=ruta_portada, max_length=100, blank=True, validators=[validar_portada],
        help_text="PNG, JPG o WebP, hasta 2 MB y 3000 × 3000 píxeles. Se muestra en formato 16:9 (si no lo es, se recorta el centro): mejor una imagen horizontal de 1280 × 720. "
        "Sin portada, el catálogo muestra un bloque de color con las iniciales del curso.",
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

    @staticmethod
    def _lineas(texto):
        """Las líneas con algo escrito, sin espacios de más: cada una es un punto de la lista."""
        return [linea.strip() for linea in (texto or "").splitlines() if linea.strip()]

    @property
    def puntos_que_aprenderas(self):
        return self._lineas(self.lo_que_aprenderas)

    @property
    def puntos_de_requisitos(self):
        return self._lineas(self.requisitos)

    @property
    def portada_url(self):
        """La dirección pública de la portada (la vista /cursos/<dirección corta>/portada/), con el código del archivo: una imagen nueva cambia la dirección."""
        return f"{reverse('cursos:portada', args=[self.slug])}?v={PurePosixPath(self.imagen.name).stem}" if self.imagen else ""

    @property
    def iniciales(self):
        """Lo que se escribe sobre la portada cuando el curso no tiene imagen."""
        return iniciales_de(self.titulo)

    @property
    def variante_de_portada(self):
        """Cuál de los colores de la portada sin imagen le toca (siempre el mismo para el mismo curso)."""
        return (self.pk or 0) % VARIANTES_SIN_IMAGEN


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


class Pedido(models.Model):
    """La compra de un curso de pago: el alumno paga por fuera (QR o transferencia), sube su comprobante y el dueño lo aprueba.

    Aprobarlo crea la inscripción (origen «pago»). El monto y la moneda se copian al crear el pedido: si el precio del curso cambia
    después, este pedido sigue valiendo lo que se le dijo a la persona.
    """

    ESTADOS = [
        ("pendiente", "Esperando el comprobante"),
        ("en_revision", "Comprobante en revisión"),
        ("aprobado", "Aprobado"),
        ("rechazado", "Rechazado"),
    ]
    ABIERTOS = ("pendiente", "en_revision", "rechazado")  # el alumno todavía puede (volver a) subir el comprobante

    alumno = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="alumno", related_name="pedidos", on_delete=models.PROTECT)
    # PROTECT en los dos: un pedido es un registro de dinero; no se borra por borrar un curso o una persona (primero se resuelve el pedido)
    curso = models.ForeignKey(Curso, verbose_name="curso", related_name="pedidos", on_delete=models.PROTECT)
    monto = models.DecimalField("monto", max_digits=8, decimal_places=2)
    moneda = models.CharField("moneda", max_length=8)
    estado = models.CharField("estado", max_length=12, choices=ESTADOS, default="pendiente")
    comprobante = models.FileField(
        "comprobante", upload_to=ruta_comprobante, max_length=200, blank=True, validators=[validar_comprobante],
        help_text="Foto o PDF, hasta 5 MB. Es privado: solo lo ven el alumno y el dueño.",
    )
    comprobante_subido = models.DateTimeField("comprobante subido el", null=True, blank=True)
    motivo_rechazo = models.CharField("motivo del rechazo", max_length=300, blank=True, help_text="Lo lee el alumno: dile qué debe corregir.")
    revisado = models.DateTimeField("revisado el", null=True, blank=True)
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="revisado por", null=True, blank=True, on_delete=models.SET_NULL, related_name="pedidos_revisados"
    )
    creado = models.DateTimeField("creado el", auto_now_add=True)

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        constraints = [
            # una persona no tiene dos pedidos sin resolver del mismo curso (un doble clic no duplica); los aprobados no cuentan
            models.UniqueConstraint(
                fields=["alumno", "curso"], condition=Q(estado__in=["pendiente", "en_revision", "rechazado"]), name="un_pedido_abierto_por_alumno_y_curso"
            ),
            models.CheckConstraint(condition=Q(monto__gt=0), name="el_monto_del_pedido_es_mayor_que_cero"),
            models.CheckConstraint(condition=~Q(estado="en_revision", comprobante=""), name="en_revision_exige_comprobante"),
        ]

    def __str__(self):
        return f"{self.referencia}: {self.alumno} → {self.curso}"

    def get_absolute_url(self):
        return reverse("cursos:pedido", args=[self.pk])

    @property
    def referencia(self):
        """El código que el alumno escribe en el detalle de su pago, para que el dueño sepa de cuál pedido es."""
        return f"PED-{self.pk:06d}"

    @property
    def esta_abierto(self):
        return self.estado in self.ABIERTOS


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
