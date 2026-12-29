"""El comprobante de pago que sube el alumno (imagen o PDF): dónde se guarda y cómo se revisa antes de guardarlo (docs/PAGOS.md).

No usa la base de datos: son funciones sueltas, y por eso se prueban muy rápido. Es un dato financiero de una persona: vive en media/,
que es privada, y solo lo abre la vista protegida (el alumno de ese pedido y el dueño).
"""
import uuid

from django.core.exceptions import ValidationError

from paginas.apariencia import extension_de, revisar_imagen

TAMANO_MAXIMO_MB = 5  # una foto de celular pesa 1-4 MB; nginx deja pasar 25 MB, así que el aviso es siempre el de la aplicación
TAMANO_MAXIMO = TAMANO_MAXIMO_MB * 1024 * 1024
LADO_MAXIMO = 12000  # píxeles: una foto de 48 megapíxeles mide unos 8000 de lado
FORMATOS_IMAGEN = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
TIPOS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".pdf": "application/pdf"}


def ruta_comprobante(pedido, nombre_original):
    """Dónde se guarda: comprobantes/pedido-<número>-<código>.<extensión>. El nombre que trae el navegador NO se usa."""
    extension = extension_de(nombre_original)
    if extension not in TIPOS:
        extension = ""
    return f"comprobantes/pedido-{pedido.pk}-{uuid.uuid4().hex[:8]}{extension}"


def tipo_de(nombre):
    """El tipo de contenido que se manda al abrirlo: sale de la extensión, que validar_comprobante ya comparó con el contenido."""
    return TIPOS.get(extension_de(nombre), "application/octet-stream")


def validar_comprobante(archivo):
    """Una foto (PNG, JPG, WebP) o un PDF de verdad, de hasta 5 MB. La extensión y el contenido deben coincidir."""
    if getattr(archivo, "_committed", False):  # ya guardado: se revisó al subirlo
        return
    if archivo.size > TAMANO_MAXIMO:
        raise ValidationError(f"El archivo pesa demasiado: el máximo son {TAMANO_MAXIMO_MB} MB.", code="muy_grande")
    extension = extension_de(archivo.name)
    if extension not in TIPOS:
        raise ValidationError("El comprobante debe ser una foto (PNG, JPG o WebP) o un PDF.", code="formato")
    if extension == ".pdf":
        archivo.seek(0)
        comienzo = archivo.read(5)
        archivo.seek(0)
        if comienzo != b"%PDF-":
            raise ValidationError("Este archivo no es un PDF: por dentro no empieza como un PDF.", code="no_es_pdf")
        return
    revisar_imagen(archivo, que="El comprobante", formatos=FORMATOS_IMAGEN, lado_maximo=LADO_MAXIMO)
