"""La portada de un curso: la imagen que sale en el catálogo y en la página del curso (docs/ARCHIVOS.md).

Igual que el logo (paginas/apariencia.py): se guarda en media/ con un nombre generado, se revisa por dentro antes de guardarla y se publica SOLO por
una vista (`/cursos/<dirección corta>/portada/`), ya achicada. El resto de media/ sigue sin ninguna ruta. Funciones sueltas, sin vistas.
"""
import io
import re
import uuid
from functools import lru_cache

from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from PIL import Image, ImageOps

from paginas.apariencia import FORMATOS_DE_LOGO, extension_de, revisar_imagen

PORTADA_MAXIMO_MB = 2
PORTADA_LADO_MAXIMO = 3000  # píxeles de ancho o de alto
# Se sirve siempre a 16:9 y a este tamaño: la tarjeta del catálogo la muestra a ~300 px y la página del curso a ~400 px, así que esto cubre pantallas de
# alta densidad. Una foto de 3000 px que pesa 2 MB no tiene por qué viajar entera a cada celular.
PORTADA_ANCHO = 960
PORTADA_ALTO = 540
VARIANTES_SIN_IMAGEN = 6  # colores distintos para la portada de un curso que no tiene imagen (estilos.css: .portada-0 … .portada-5)


def ruta_portada(curso, nombre_original):
    """Dónde se guarda: portadas/curso-<código>.<extensión>. El nombre que trae el navegador NO se usa.

    El código cambia con cada imagen nueva, y eso sirve para que el navegador no muestre la vieja (se pone en la dirección).
    """
    extension = extension_de(nombre_original)
    if extension not in FORMATOS_DE_LOGO:
        extension = ""
    return f"portadas/curso-{uuid.uuid4().hex[:8]}{extension}"


def validar_portada(archivo):
    """PNG, JPG o WebP de verdad (la extensión y el contenido deben coincidir), de hasta 2 MB y 3000 × 3000 píxeles."""
    if getattr(archivo, "_committed", False):  # ya guardado: se revisó al subirlo
        return
    if archivo.size > PORTADA_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(f"La portada pesa demasiado: el máximo son {PORTADA_MAXIMO_MB} MB.", code="muy_grande")
    revisar_imagen(archivo, que="La portada", formatos=FORMATOS_DE_LOGO, lado_maximo=PORTADA_LADO_MAXIMO)


def reducir_portada(datos):
    """La portada como WebP de 16:9 (recortada al centro), en bytes.

    `ImageOps.fit` achica y recorta hasta llenar el cuadro sin deformar; `exif_transpose` endereza la foto de celular que viene girada. La
    transparencia se rellena de blanco (un WebP sin transparencia no deja ver nada detrás y el fondo negro por defecto se vería roto).
    """
    with Image.open(io.BytesIO(datos)) as original:
        imagen = ImageOps.exif_transpose(original).convert("RGBA")
    fondo = Image.new("RGBA", imagen.size, (255, 255, 255, 255))
    imagen = Image.alpha_composite(fondo, imagen).convert("RGB")
    imagen = ImageOps.fit(imagen, (PORTADA_ANCHO, PORTADA_ALTO), Image.Resampling.LANCZOS)
    salida = io.BytesIO()
    imagen.save(salida, format="WEBP", quality=82)
    return salida.getvalue()


@lru_cache(maxsize=64)
def portada_para_servir(nombre):
    """Los bytes (WebP) de la portada guardada con este nombre, ya achicada. El nombre cambia con cada imagen nueva: el caché nunca queda viejo.

    Se guarda en memoria: el navegador la pide una vez al día (Cache-Control), pero un robot que la pida mil veces no cuesta mil achicados.
    """
    with default_storage.open(nombre, "rb") as archivo:
        return reducir_portada(archivo.read())


def iniciales_de(titulo):
    """Las dos primeras letras (de las dos primeras palabras con más de 2 letras) del título, en mayúscula: van sobre la portada sin imagen."""
    palabras = [p for p in re.findall(r"[^\W_]+", titulo or "") if len(p) > 2] or re.findall(r"[^\W_]+", titulo or "")
    return "".join(p[0] for p in palabras[:2]).upper() or "•"
