"""Importar lecciones desde una lista pegada en el panel (docs/IMPORTAR.md).

Cada línea es una lección: «título | enlace del video | minutos» (el enlace y los minutos son opcionales; también se acepta lo que se
copia de una hoja de cálculo, que separa con tabulaciones). Primero se REVISA (qué se crearía, qué se omite por repetido, qué línea
tiene un error) y después se importa. Importar la misma lista dos veces no crea nada la segunda vez.
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import Max

from .models import Curso, Leccion
from .videos import SERVIDORES_DE_YOUTUBE, id_de_youtube

MAXIMO_DE_LINEAS = 200
MAXIMO_DE_CARACTERES = 100_000
MAXIMO_DEL_TITULO = Leccion._meta.get_field("titulo").max_length
MAXIMO_DEL_ENLACE = Leccion._meta.get_field("url_video").max_length
MAXIMO_DE_MINUTOS = 32767  # PositiveSmallIntegerField
MAXIMO_DE_ORDEN = 32767

NUEVA, REPETIDA, ERROR = "nueva", "repetida", "error"

# solo http y https: un enlace «javascript:…» no es un video y la lección lo mostraría como enlace
_validar_enlace = URLValidator(schemes=["http", "https"])


@dataclass
class Linea:
    numero: int  # el número que ve la persona: el de su lista, contando las líneas en blanco
    texto: str
    titulo: str = ""
    enlace: str = ""
    minutos: int = 0
    estado: str = NUEVA
    motivo: str = ""


@dataclass
class Resultado:
    lineas: list = field(default_factory=list)
    aviso: str = ""  # un problema de toda la lista (demasiado larga, vacía…)

    def con_estado(self, estado):
        return [una for una in self.lineas if una.estado == estado]

    @property
    def nuevas(self):
        return self.con_estado(NUEVA)

    @property
    def repetidas(self):
        return self.con_estado(REPETIDA)

    @property
    def errores(self):
        return self.con_estado(ERROR)


def _titulo_normalizado(titulo):
    return " ".join(titulo.split()).casefold()


def clave_de_video(enlace):
    """Lo que identifica a un video: su identificador de YouTube (da igual la forma del enlace) o, si no es de YouTube, el enlace mismo."""
    if not enlace:
        return None
    identificador = id_de_youtube(enlace)
    return ("youtube", identificador) if identificador else ("enlace", enlace.rstrip("/"))


def _es_enlace_de_youtube(enlace):
    servidor = (urlsplit(enlace).hostname or "").lower()
    return servidor == "youtu.be" or servidor in SERVIDORES_DE_YOUTUBE


def _leer(numero, texto):
    """Una línea de la lista, ya separada y revisada por sí sola (lo repetido se mira después, con las demás)."""
    una = Linea(numero, texto)
    if "|" in texto:
        partes = [parte.strip() for parte in texto.split("|")]
    elif "\t" in texto:
        partes = [parte.strip() for parte in texto.split("\t")]
    else:
        partes = [texto]
    if len(partes) > 3:
        una.estado, una.motivo = ERROR, "Sobran separadores: usa «título | enlace | minutos»."
        return una
    titulo, enlace, minutos = (partes + ["", ""])[:3]
    una.titulo, una.enlace = titulo, enlace

    if not titulo:
        una.estado, una.motivo = ERROR, "Falta el título."
    elif len(titulo) > MAXIMO_DEL_TITULO:
        una.estado, una.motivo = ERROR, f"El título tiene {len(titulo)} letras: el máximo es {MAXIMO_DEL_TITULO}."
    elif enlace and len(enlace) > MAXIMO_DEL_ENLACE:
        una.estado, una.motivo = ERROR, f"El enlace es demasiado largo: el máximo es {MAXIMO_DEL_ENLACE} letras."
    elif enlace and not _enlace_valido(enlace):
        una.estado, una.motivo = ERROR, "El enlace no es válido: debe empezar con http:// o https://."
    elif enlace and _es_enlace_de_youtube(enlace) and not id_de_youtube(enlace):
        una.estado, una.motivo = ERROR, "Es un enlace de YouTube pero no reconozco el video (¿una lista de reproducción? Pega el enlace de cada video)."
    elif minutos and not re.fullmatch(r"[0-9]{1,5}", minutos):
        una.estado, una.motivo = ERROR, "Los minutos deben ser un número entero (por ejemplo 7)."
    elif minutos and int(minutos) > MAXIMO_DE_MINUTOS:
        una.estado, una.motivo = ERROR, f"Los minutos no pueden pasar de {MAXIMO_DE_MINUTOS}."
    else:
        una.minutos = int(minutos) if minutos else 0
    return una


def _enlace_valido(enlace):
    try:
        _validar_enlace(enlace)
    except ValidationError:
        return False
    return True


def analizar(texto, modulo):
    """Revisa la lista contra lo que ya hay en el curso. No escribe nada en la base (una sola consulta).

    Una línea es REPETIDA si su video ya está en alguna lección del mismo curso (o antes en la misma lista); si no trae enlace, si ya hay
    una lección con ese título en el módulo (o antes en la lista). Los errores no impiden importar las demás líneas.
    """
    if len(texto) > MAXIMO_DE_CARACTERES:
        return Resultado(aviso=f"El texto es demasiado largo: el máximo es {MAXIMO_DE_CARACTERES:,} letras.".replace(",", "."))
    lineas = [_leer(numero, linea.strip()) for numero, linea in enumerate(texto.splitlines(), start=1) if linea.strip()]
    if not lineas:
        return Resultado(aviso="No hay nada que importar: escribe al menos una línea.")
    if len(lineas) > MAXIMO_DE_LINEAS:
        return Resultado(aviso=f"Pegaste {len(lineas)} lecciones: el máximo por importación es {MAXIMO_DE_LINEAS}. Hazlo en partes.")

    existentes = list(Leccion.objects.filter(modulo__curso_id=modulo.curso_id).values_list("titulo", "url_video", "modulo_id"))
    videos_del_curso = {clave_de_video(enlace): titulo for titulo, enlace, _ in existentes if enlace}
    titulos_del_modulo = {_titulo_normalizado(titulo) for titulo, _, modulo_id in existentes if modulo_id == modulo.pk}

    vistas = {}  # clave → número de la línea donde apareció primero
    for una in lineas:
        if una.estado == ERROR:
            continue
        clave = clave_de_video(una.enlace) or ("titulo", _titulo_normalizado(una.titulo))
        if clave[0] != "titulo" and clave in videos_del_curso:
            una.estado, una.motivo = REPETIDA, f"Ese video ya está en la lección «{videos_del_curso[clave]}»."
        elif clave[0] == "titulo" and clave[1] in titulos_del_modulo:
            una.estado, una.motivo = REPETIDA, "Ya hay una lección con ese título en este módulo."
        elif clave in vistas:
            una.estado, una.motivo = REPETIDA, f"Repetida en tu lista (ya estaba en la línea {vistas[clave]})."
        else:
            vistas[clave] = una.numero
    return Resultado(lineas)


def importar(modulo, texto):
    """Crea las lecciones nuevas al final del módulo. Devuelve (las lecciones creadas, el resultado de la revisión).

    Todo ocurre en una transacción y con el curso bloqueado: dos importaciones seguidas (un doble clic) se turnan, y la segunda ya ve
    lo que dejó la primera, así que no duplica.
    """
    with transaction.atomic():
        Curso.objects.select_for_update().get(pk=modulo.curso_id)
        resultado = analizar(texto, modulo)
        nuevas = resultado.nuevas
        if not nuevas:
            return [], resultado
        ultimo = Leccion.objects.filter(modulo=modulo).aggregate(Max("orden"))["orden__max"] or 0
        if ultimo + len(nuevas) > MAXIMO_DE_ORDEN:
            resultado.aviso = f"Este módulo no tiene sitio para {len(nuevas)} lecciones más."
            return [], resultado
        lecciones = [
            Leccion(modulo=modulo, titulo=una.titulo, url_video=una.enlace, minutos=una.minutos, orden=ultimo + posicion)
            for posicion, una in enumerate(nuevas, start=1)
        ]
        return Leccion.objects.bulk_create(lecciones), resultado
