"""Las guías en PDF y EPUB que el dueño sube desde el panel: dónde se guardan con qué nombre y cómo se revisan antes de guardarlas.

No usa la base de datos: son funciones sueltas, y por eso se prueban muy rápido.
"""
import uuid
import zipfile
from pathlib import PurePosixPath

from django.core.exceptions import ValidationError
from django.utils.text import slugify

TAMANO_MAXIMO_MB = 20  # nginx deja pasar 25 MB (client_max_body_size 25m): 5 MB de margen para el resto del formulario; con 20m exactos nginx rechazaba guías válidas (docs/ENSAYO.md)
TAMANO_MAXIMO = TAMANO_MAXIMO_MB * 1024 * 1024
EXTENSIONES = {".pdf", ".epub"}


def ruta_guia(leccion, nombre_original):
    """Dónde se guarda una guía: guias/<dirección corta del curso>/<título de la lección>-<código>.<extensión>.

    El nombre que trae el navegador NO se usa: lo escribe quien sube el archivo y podría traer rutas raras (../../algo.pdf).
    Del nombre original solo se toma la extensión, y solo si es una de las permitidas.
    """
    extension = PurePosixPath(nombre_original.replace("\\", "/")).suffix.lower()
    if extension not in EXTENSIONES:
        extension = ""
    titulo = slugify(leccion.titulo)[:60] or "leccion"
    curso = leccion.modulo.curso.slug
    return f"guias/{curso}/{titulo}-{uuid.uuid4().hex[:8]}{extension}"


def _ya_guardado(archivo):
    """Un archivo que ya está en el disco (no se acaba de subir) no se vuelve a revisar: se revisó cuando se subió."""
    return getattr(archivo, "_committed", False)


def validar_tamano(archivo):
    if _ya_guardado(archivo):
        return
    if archivo.size > TAMANO_MAXIMO:
        raise ValidationError(f"El archivo pesa demasiado: el máximo son {TAMANO_MAXIMO_MB} MB.", code="muy_grande")


def validar_pdf(archivo):
    """Un PDF de verdad empieza con «%PDF-». Un .exe al que le cambiaron el nombre a .pdf no."""
    if _ya_guardado(archivo):
        return
    archivo.seek(0)
    comienzo = archivo.read(5)
    archivo.seek(0)
    if comienzo != b"%PDF-":
        raise ValidationError("Este archivo no es un PDF: por dentro no empieza como un PDF.", code="no_es_pdf")


def validar_epub(archivo):
    """Un EPUB es un ZIP cuyo primer archivo se llama «mimetype» y dice application/epub+zip."""
    if _ya_guardado(archivo):
        return
    archivo.seek(0)
    try:
        with zipfile.ZipFile(archivo) as zip_epub:
            es_epub = zip_epub.read("mimetype").strip() == b"application/epub+zip"
    except (zipfile.BadZipFile, KeyError):
        es_epub = False
    finally:
        archivo.seek(0)
    if not es_epub:
        raise ValidationError("Este archivo no es un EPUB: por dentro no tiene la forma de un EPUB.", code="no_es_epub")
