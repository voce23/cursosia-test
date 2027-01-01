from pathlib import PurePosixPath

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

from .apariencia import COLOR_FONDO_POR_DEFECTO, COLOR_MARCA_POR_DEFECTO, ruta_logo, ruta_qr, validar_color, validar_logo, validar_qr
from .legales import por_completar


AVISO_ANTERIOR = "Este curso es de pago. Para inscribirte, escríbenos desde la página de contacto y te decimos cómo pagar."  # el de las etapas 39 a 44
AVISO_CURSO_DE_PAGO_POR_DEFECTO = (
    "Este curso es de pago. Pulsa «Comprar», paga con el QR o por transferencia y sube tu comprobante: cuando lo revisemos, quedas inscrito."
)
INSTRUCCIONES_DE_PAGO_POR_DEFECTO = (
    "1. Haz el pago por el monto exacto, con el QR o con una transferencia a los datos de abajo.\n"
    "2. Escribe el código de tu pedido en el detalle o glosa del pago.\n"
    "3. Sube aquí la foto o el PDF de tu comprobante. Lo revisamos y quedas inscrito."
)


class AjustesSitio(models.Model):
    """Los textos principales del sitio. Hay una sola fila: la tabla guarda los ajustes de todo el sitio."""

    nombre_sitio = models.CharField("nombre del sitio", max_length=60, default="yase")
    lema = models.CharField("lema", max_length=120, default="Cursos en línea, a tu ritmo")
    texto_inicio = models.TextField(
        "texto de la página de inicio",
        blank=True,
        default="Muy pronto vas a ver aquí el catálogo de cursos.",
    )
    mostrar_cursos_en_inicio = models.BooleanField(
        "mostrar los cursos más recientes en el inicio", default=True,
        help_text="Desmárcalo si prefieres un inicio solo con tu texto.",
    )
    titulo_cursos_inicio = models.CharField(
        "título de los cursos del inicio", max_length=60, blank=True, default="Cursos recientes",
        help_text="El título sobre los cursos que salen en el inicio (los 5 últimos publicados; en pantallas más chicas se ven 4). Vacío = sin título.",
    )
    texto_catalogo = models.TextField(
        "texto de la página de cursos", blank=True,
        help_text="Lo que sale bajo el título «Cursos», en el catálogo. Texto normal, sin formato. Si lo dejas vacío se usa el lema del sitio.",
    )

    descripcion_sitio = models.CharField(
        "descripción del sitio", max_length=160, blank=True,
        help_text="Una o dos frases que salen en Google y al compartir el sitio en redes. Si la dejas vacía se usa el lema.",
    )

    correo_contacto = models.EmailField("correo de contacto", blank=True, help_text="Sale en el pie de página.")
    whatsapp = models.CharField(
        "WhatsApp", max_length=16, blank=True,
        validators=[RegexValidator(r"^\d{7,15}$", "Solo números, con el código del país y sin el +. Por ejemplo: 59171234567.")],
        help_text="Con el código del país, solo números. Por ejemplo: 59171234567.",
    )
    facebook = models.URLField("Facebook", blank=True, help_text="La dirección completa, con https://.")
    instagram = models.URLField("Instagram", blank=True, help_text="La dirección completa, con https://.")
    youtube = models.URLField("YouTube", blank=True, help_text="La dirección completa, con https://.")

    aviso_curso_de_pago = models.TextField(
        "aviso de los cursos de pago", blank=True,
        default=AVISO_CURSO_DE_PAGO_POR_DEFECTO,
        help_text="Lo ve quien mira un curso de pago sin estar inscrito. Texto normal, sin formato.",
    )
    moneda = models.CharField("moneda", max_length=8, default="Bs", help_text="Sale junto al precio de los cursos. Por ejemplo: Bs o USD. No se convierte nada: es solo el nombre.")
    qr_pago = models.ImageField(
        "QR de cobro", upload_to=ruta_qr, max_length=100, blank=True, validators=[validar_qr],
        help_text="PNG, JPG o WebP, hasta 2 MB. Lo ve cada alumno solo dentro de su pedido.",
    )
    datos_transferencia = models.TextField(
        "datos para la transferencia", blank=True, help_text="Banco, número de cuenta, titular… Se muestran en el pedido, tal como los escribas aquí. Texto normal, sin formato."
    )
    instrucciones_pago = models.TextField(
        "instrucciones de pago", blank=True, default=INSTRUCCIONES_DE_PAGO_POR_DEFECTO,
        help_text="Qué debe hacer el alumno para pagar. Texto normal, sin formato.",
    )

    avisos_por_correo = models.BooleanField(
        "enviar avisos por correo", default=True,
        help_text="Los avisos de los pagos y de los mensajes de contacto. Desmárcalo para pausarlos todos. La recuperación de contraseña no depende de esto.",
    )
    firma_correos = models.TextField(
        "firma de los correos", blank=True, default="Gracias por estudiar con nosotros.",
        help_text="Va al final de los correos que reciben los alumnos. Texto normal, sin formato.",
    )

    logo = models.ImageField(
        "logo", upload_to=ruta_logo, max_length=100, blank=True, validators=[validar_logo],
        help_text="PNG, JPG o WebP, hasta 2 MB y 2000 × 2000 píxeles. Si lo dejas vacío, se usa el logo de siempre.",
    )
    nombre_junto_al_logo = models.BooleanField("mostrar el nombre del sitio junto al logo", default=True, help_text="Desmárcalo si tu logo ya trae el nombre escrito.")
    color_marca = models.CharField("color de la marca", max_length=7, default=COLOR_MARCA_POR_DEFECTO, validators=[validar_color], help_text="Botones, enlaces y detalles.")
    color_fondo = models.CharField("color de fondo", max_length=7, default=COLOR_FONDO_POR_DEFECTO, validators=[validar_color], help_text="El fondo de todas las páginas. Mejor uno claro.")

    class Meta:
        verbose_name = "ajuste del sitio"
        verbose_name_plural = "ajustes del sitio"

    def __str__(self):
        return self.nombre_sitio

    def get_absolute_url(self):
        return reverse("paginas:inicio")  # el panel muestra el botón «Ver en el sitio»

    @property
    def logo_url(self):
        """La dirección pública del logo (la vista /logo/), con el código del archivo: un logo nuevo cambia la dirección y el navegador no muestra el viejo."""
        return f"{reverse('paginas:logo')}?v={PurePosixPath(self.logo.name).stem}" if self.logo else ""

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


class CorreoSaliente(models.Model):
    """Un correo que el sitio mandó (o intentó mandar) por su cuenta: avisos de pagos y de mensajes de contacto.

    Sirve para ver qué se mandó, saber cuáles fallaron (el servidor de correo puede caerse) y reintentarlos desde el panel.
    NO guarda los correos de recuperar contraseña: llevan un enlace secreto y no deben quedar en la base.
    """

    TIPOS = [
        ("comprobante_recibido", "Al alumno: recibimos tu comprobante"),
        ("pago_aprobado", "Al alumno: pago aprobado"),
        ("pago_rechazado", "Al alumno: pago rechazado"),
        ("aviso_comprobante", "Al dueño: comprobante por revisar"),
        ("aviso_contacto", "Al dueño: mensaje de contacto"),
    ]
    ESTADOS = [("pendiente", "Por enviar"), ("enviado", "Enviado"), ("fallido", "Falló")]

    destinatario = models.EmailField("para")
    asunto = models.CharField("asunto", max_length=200)
    cuerpo = models.TextField("mensaje")
    responder_a = models.EmailField("responder a", blank=True)
    tipo = models.CharField("tipo", max_length=20, choices=TIPOS)
    estado = models.CharField("estado", max_length=10, choices=ESTADOS, default="pendiente")
    intentos = models.PositiveSmallIntegerField("intentos", default=0)
    error = models.CharField("último error", max_length=300, blank=True)
    creado = models.DateTimeField("creado el", auto_now_add=True)
    enviado = models.DateTimeField("enviado el", null=True, blank=True)

    class Meta:
        ordering = ["-creado", "-id"]
        verbose_name = "correo enviado"
        verbose_name_plural = "correos enviados"

    def __str__(self):
        return f"{self.asunto} → {self.destinatario}"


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



class Pagina(models.Model):
    """Una página de texto que el dueño escribe desde el panel (quiénes somos, términos, privacidad…). Vive en /p/<dirección corta>/."""

    titulo = models.CharField("título", max_length=120)
    slug = models.SlugField("dirección corta", max_length=80, unique=True, help_text="Va en la dirección web: solo letras, números y guiones.")
    contenido = models.TextField("texto", blank=True, help_text="Texto normal: una línea en blanco separa los párrafos. No lleva formato ni HTML.")
    publicada = models.BooleanField("publicada", default=False, help_text="Una página sin publicar es un borrador: el público no la ve.")
    en_pie = models.BooleanField("mostrar en el pie de página", default=False, help_text="Úsalo para las páginas legales: términos, privacidad…")
    actualizada = models.DateTimeField("actualizada el", auto_now=True)

    class Meta:
        ordering = ["titulo"]
        verbose_name = "página"
        verbose_name_plural = "páginas"

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("paginas:pagina", args=[self.slug])  # el panel muestra el botón «Ver en el sitio»

    @property
    def partes_por_completar(self):
        """Cuántos «[COMPLETAR: …]» quedan en el texto (los borradores legales los traen: docs/LEGAL.md)."""
        return por_completar(self.contenido)

    def clean(self):
        # una página con huecos sin llenar jamás se muestra al público: el visitante leería «[COMPLETAR: nombre del titular]»
        if self.publicada and self.partes_por_completar:
            raise ValidationError({"publicada": f"Todavía quedan {self.partes_por_completar} partes por completar («[COMPLETAR: …]»). Llénalas y borra las marcas antes de publicar."})


class ItemMenu(models.Model):
    """Un enlace del menú de arriba. Entrar, Crear cuenta y Salir no están aquí: salen solos según quién mira."""

    DESTINOS = [
        ("inicio", "Inicio"),
        ("cursos", "Catálogo de cursos"),
        ("contacto", "Contacto"),
        ("preguntas", "Preguntas frecuentes"),
        ("pagina", "Una página (elígela abajo)"),
        ("externo", "Otro sitio web (escribe la dirección abajo)"),
    ]
    RUTAS = {"inicio": "paginas:inicio", "cursos": "cursos:catalogo", "contacto": "paginas:contacto", "preguntas": "paginas:preguntas"}

    etiqueta = models.CharField("texto del enlace", max_length=40)
    destino = models.CharField("a dónde lleva", max_length=10, choices=DESTINOS, default="pagina")
    pagina = models.ForeignKey(Pagina, verbose_name="página", null=True, blank=True, on_delete=models.CASCADE, help_text="Solo si «a dónde lleva» es una página.")
    url_externa = models.URLField("dirección externa", blank=True, help_text="Solo si lleva a otro sitio web. Con https://.")
    orden = models.PositiveSmallIntegerField("orden", default=1, help_text="El 1 sale primero (a la izquierda).")
    visible = models.BooleanField("visible", default=True)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "elemento del menú"
        verbose_name_plural = "elementos del menú"

    def __str__(self):
        return self.etiqueta

    def clean(self):
        if self.destino == "pagina" and not self.pagina_id:
            raise ValidationError({"pagina": "Elige la página a la que lleva este enlace."})
        if self.destino == "externo" and not self.url_externa:
            raise ValidationError({"url_externa": "Escribe la dirección completa, con https://."})

    @property
    def url(self):
        if self.destino == "pagina":
            return self.pagina.get_absolute_url()
        if self.destino == "externo":
            return self.url_externa
        return reverse(self.RUTAS[self.destino])

    @property
    def se_muestra(self):
        """Un enlace a una página que todavía es borrador no se muestra: llevaría a un 404."""
        return self.visible and (self.destino != "pagina" or (self.pagina_id is not None and self.pagina.publicada))


class PreguntaFrecuente(models.Model):
    pregunta = models.CharField("pregunta", max_length=200)
    respuesta = models.TextField("respuesta", help_text="Texto normal: una línea en blanco separa los párrafos.")
    orden = models.PositiveSmallIntegerField("orden", default=1, help_text="El 1 sale primero.")
    visible = models.BooleanField("visible", default=True)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "pregunta frecuente"
        verbose_name_plural = "preguntas frecuentes"

    def __str__(self):
        return self.pregunta


class Testimonio(models.Model):
    """Lo que dice un alumno. Sale en la página de inicio."""

    nombre = models.CharField("nombre", max_length=80)
    detalle = models.CharField("detalle", max_length=120, blank=True, help_text="Por ejemplo: «alumna del curso de Python».")
    texto = models.TextField("lo que dijo", max_length=600)
    orden = models.PositiveSmallIntegerField("orden", default=1, help_text="El 1 sale primero.")
    visible = models.BooleanField("visible", default=True)

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "testimonio"
        verbose_name_plural = "testimonios"

    def __str__(self):
        return f"{self.nombre}: {self.texto[:40]}"
