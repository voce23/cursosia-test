import re
from urllib.parse import parse_qs, urlparse

SERVIDORES_DE_YOUTUBE = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtube-nocookie.com", "www.youtube-nocookie.com"}
ID_DE_VIDEO = re.compile(r"^[A-Za-z0-9_-]{11}$")


def id_de_youtube(enlace):
    """El identificador de 11 letras de un video de YouTube, o "" si el enlace no es de YouTube.

    Entiende las formas comunes: youtube.com/watch?v=ID, youtu.be/ID, youtube.com/embed/ID y youtube.com/shorts/ID.
    """
    try:
        partes = urlparse((enlace or "").strip())
    except ValueError:
        return ""
    if partes.scheme not in ("http", "https"):
        return ""
    servidor = (partes.hostname or "").lower()
    if servidor == "youtu.be":
        candidato = partes.path.strip("/")
    elif servidor in SERVIDORES_DE_YOUTUBE:
        trozos = [t for t in partes.path.split("/") if t]
        if partes.path == "/watch":
            candidato = parse_qs(partes.query).get("v", [""])[0]
        elif len(trozos) == 2 and trozos[0] in ("embed", "shorts"):
            candidato = trozos[1]
        else:
            return ""
    else:
        return ""
    return candidato if ID_DE_VIDEO.match(candidato) else ""
