"""La apariencia del sitio que el dueño elige desde el panel: el logo y los colores.

Son funciones sueltas (no usan la base): por eso se prueban muy rápido.
"""
import io
import re
import uuid
from functools import lru_cache
from pathlib import PurePosixPath

from django.core.files.storage import default_storage

from django.core.exceptions import ValidationError
from PIL import Image

# un azul con contraste de 4,8 sobre el fondo y 5,2 con texto blanco: pasa la recomendación de 4,5 (el #2f6bff de antes daba 4,2 sobre el fondo)
COLOR_MARCA_POR_DEFECTO = "#2a62ee"
COLOR_FONDO_POR_DEFECTO = "#f6f7fb"
COLOR_DEL_TEXTO = "#1d1b34"  # el texto del sitio (estilos.css): sobre él se mide el contraste del fondo
PATRON_COLOR = re.compile(r"^#[0-9a-fA-F]{6}$")

LOGO_MAXIMO_MB = 2
LOGO_LADO_MAXIMO = 2000  # píxeles de ancho o de alto
# El logo se ve a 36 px de alto y como mucho 180 px de ancho (estilos.css). Se sirve al doble, para pantallas de alta densidad:
# un logo de 2000 px que pesa 1,8 MB no tiene por qué viajar entero a cada celular, dos veces por página (imagen e icono de pestaña).
LOGO_SERVIDO_ALTO = 72
LOGO_SERVIDO_ANCHO = 360
# extensión → formato que debe tener la imagen por dentro. SVG no está: un SVG puede llevar scripts.
FORMATOS_DE_LOGO = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
TIPOS_DE_LOGO = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


# --- el logo ---


def extension_de(nombre):
    return PurePosixPath(nombre.replace("\\", "/")).suffix.lower()


def ruta_logo(ajustes, nombre_original):
    """Dónde se guarda el logo: sitio/logo-<código>.<extensión>. El nombre que trae el navegador NO se usa.

    El código cambia con cada logo nuevo, y eso sirve para que el navegador no muestre el viejo (se pone en la dirección).
    """
    extension = extension_de(nombre_original)
    if extension not in FORMATOS_DE_LOGO:
        extension = ""
    return f"sitio/logo-{uuid.uuid4().hex[:8]}{extension}"


def validar_logo(archivo):
    """PNG, JPG o WebP de verdad (la extensión y el contenido deben coincidir), de hasta 2 MB y 2000 × 2000 píxeles."""
    if getattr(archivo, "_committed", False):  # ya guardado: se revisó al subirlo
        return
    if archivo.size > LOGO_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(f"El logo pesa demasiado: el máximo son {LOGO_MAXIMO_MB} MB.", code="muy_grande")
    esperado = FORMATOS_DE_LOGO.get(extension_de(archivo.name))
    if esperado is None:
        raise ValidationError("El logo debe ser PNG, JPG o WebP.", code="formato")
    archivo.seek(0)
    try:
        with Image.open(archivo) as imagen:
            formato, (ancho, alto) = imagen.format, imagen.size
            imagen.verify()  # lee la imagen por dentro: un archivo roto o disfrazado falla aquí
    except Exception:  # Pillow tiene muchas formas de quejarse: cualquiera significa «esto no es una imagen»
        raise ValidationError("Este archivo no es una imagen válida.", code="no_es_imagen")
    finally:
        archivo.seek(0)
    if formato != esperado:
        raise ValidationError(f"La extensión dice {esperado} pero por dentro es {formato}. Exporta el logo de nuevo.", code="no_coincide")
    if ancho > LOGO_LADO_MAXIMO or alto > LOGO_LADO_MAXIMO:
        raise ValidationError(f"El logo mide {ancho} × {alto} píxeles: el máximo es {LOGO_LADO_MAXIMO} × {LOGO_LADO_MAXIMO}.", code="muy_grande")


def revisar_imagen(archivo, *, que, formatos, lado_maximo):
    """Revisa que `archivo` sea una imagen de verdad de uno de los `formatos` ({extensión: formato}) y que no pase de `lado_maximo` píxeles.

    La extensión y el contenido deben coincidir: un .png que por dentro es otra cosa se rechaza. Devuelve el formato que tiene por dentro.
    `que` es cómo se llama en los avisos («El QR», «El comprobante»). No mira el peso: cada archivo tiene su límite.
    """
    esperado = formatos.get(extension_de(archivo.name))
    if esperado is None:
        raise ValidationError(f"{que} debe ser PNG, JPG o WebP.", code="formato")
    archivo.seek(0)
    try:
        with Image.open(archivo) as imagen:
            formato, (ancho, alto) = imagen.format, imagen.size
            imagen.verify()  # lee la imagen por dentro: un archivo roto o disfrazado falla aquí
    except Exception:  # Pillow tiene muchas formas de quejarse: cualquiera significa «esto no es una imagen»
        raise ValidationError("Este archivo no es una imagen válida.", code="no_es_imagen")
    finally:
        archivo.seek(0)
    if formato != esperado:
        raise ValidationError(f"La extensión dice {esperado} pero por dentro es {formato}. Exporta la imagen de nuevo.", code="no_coincide")
    if ancho > lado_maximo or alto > lado_maximo:
        raise ValidationError(f"{que} mide {ancho} × {alto} píxeles: el máximo es {lado_maximo} × {lado_maximo}.", code="muy_grande")
    return formato


# --- el QR de cobro (etapa 45) ---

QR_MAXIMO_MB = 2
QR_LADO_MAXIMO = 3000


def ruta_qr(ajustes, nombre_original):
    """Dónde se guarda el QR de cobro: sitio/qr-pago-<código>.<extensión>. Igual que el logo, el nombre del navegador NO se usa."""
    extension = extension_de(nombre_original)
    if extension not in FORMATOS_DE_LOGO:
        extension = ""
    return f"sitio/qr-pago-{uuid.uuid4().hex[:8]}{extension}"


def validar_qr(archivo):
    """PNG, JPG o WebP de verdad, de hasta 2 MB y 3000 × 3000 píxeles. Se ve solo desde el pedido de cada alumno, nunca por /media/."""
    if getattr(archivo, "_committed", False):  # ya guardado: se revisó al subirlo
        return
    if archivo.size > QR_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(f"El QR pesa demasiado: el máximo son {QR_MAXIMO_MB} MB.", code="muy_grande")
    revisar_imagen(archivo, que="El QR", formatos=FORMATOS_DE_LOGO, lado_maximo=QR_LADO_MAXIMO)


def reducir_logo(datos, extension):
    """El logo achicado al tamaño en que se ve, como bytes; None si ya es así de chico (entonces se sirve tal cual).

    Usa `Image.thumbnail` (L6, cap. 8): achica EN SITIO hasta que quepa en el cuadro, mantiene la proporción y nunca agranda.
    Conserva el formato y la transparencia. Un WebP animado queda con su primer cuadro.
    """
    with Image.open(io.BytesIO(datos)) as imagen:
        if imagen.width <= LOGO_SERVIDO_ANCHO and imagen.height <= LOGO_SERVIDO_ALTO:
            return None
        formato = FORMATOS_DE_LOGO[extension]
        # los colores con paleta se achican mal: se pasan a RGBA; un JPG no tiene transparencia
        imagen = imagen.convert("RGB" if formato == "JPEG" else "RGBA")
        imagen.thumbnail((LOGO_SERVIDO_ANCHO, LOGO_SERVIDO_ALTO), Image.Resampling.LANCZOS)
        salida = io.BytesIO()
        imagen.save(salida, format=formato, optimize=True)
        return salida.getvalue()


@lru_cache(maxsize=2)
def logo_para_servir(nombre):
    """(bytes, extensión) del logo guardado con este nombre, ya achicado. El nombre cambia en cada logo nuevo, así que el caché nunca queda viejo.

    Se guarda en memoria: el navegador lo pide una vez por semana (Cache-Control), pero un robot que lo pida mil veces no cuesta mil achicados.
    """
    extension = extension_de(nombre)
    with default_storage.open(nombre, "rb") as archivo:
        original = archivo.read()
    return reducir_logo(original, extension) or original


# --- los colores ---


def es_color(valor):
    return bool(PATRON_COLOR.match(valor or ""))


def color_o_defecto(valor, defecto):
    """Un color que no sea #rrggbb jamás llega al CSS (aunque lo hayan escrito en la base sin pasar por el panel)."""
    return valor if es_color(valor) else defecto


def validar_color(valor):
    if not es_color(valor):
        raise ValidationError("Escribe el color como #rrggbb, por ejemplo #2a62ee.", code="color")


def luminancia(color):
    """Qué tan claro es un color, de 0 (negro) a 1 (blanco), con la fórmula de las pautas de accesibilidad (WCAG 2)."""
    canales = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    """La razón de contraste entre dos colores: de 1 (iguales) a 21 (blanco y negro). Para leer bien hace falta 4,5 o más."""
    claro, oscuro = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def color_sobre(fondo):
    """El texto que se lee mejor sobre un color: blanco u oscuro, el que dé más contraste."""
    return "#ffffff" if contraste("#ffffff", fondo) >= contraste(COLOR_DEL_TEXTO, fondo) else COLOR_DEL_TEXTO


def avisos_de_contraste(marca, fondo):
    """Frases para el dueño si los colores elegidos se leerían mal. No bloquean: avisan."""
    avisos = []
    if contraste(marca, fondo) < 4.5:
        avisos.append(f"El color de la marca casi no se distingue del fondo (contraste {contraste(marca, fondo):.1f}; lo recomendable es 4,5 o más): los enlaces se leerían mal.")
    if contraste(COLOR_DEL_TEXTO, fondo) < 4.5:
        avisos.append(f"El texto oscuro casi no se lee sobre ese fondo (contraste {contraste(COLOR_DEL_TEXTO, fondo):.1f}; lo recomendable es 4,5 o más). Elige un fondo más claro.")
    return avisos
