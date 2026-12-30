"""Busca secretos en lo que se sube a Git (etapa 49; docs/SECRETOS.md).

Revisa dos cosas: (1) los archivos que Git ya sigue o que se subirían con el próximo `git add` (los ignorados no cuentan) y (2) con
`--historial`, cada línea que alguna vez se agregó en cualquier commit de cualquier rama. Busca claves privadas, llaves y tokens de servicios
conocidos, direcciones con usuario y contraseña, y asignaciones tipo SECRET_KEY=valor o DB_PASSWORD=valor con un valor real. Nunca imprime el
valor encontrado (la salida acaba en terminales, registros y capturas): solo archivo, línea, regla y cuántos caracteres tenía.

Uso, desde la carpeta lms:  python comprobar_secretos.py [--historial]      Termina con 1 si encontró algo.

NO es un escáner completo (no detecta un secreto con un formato desconocido): es una red de seguridad contra el descuido más común.
"""
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MAX_BYTES = 1_000_000

# (nombre de la regla, patrón). Los patrones de servicios tienen un formato propio y casi no dan falsos positivos.
REGLAS_DE_FORMATO = [
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("llave de acceso de AWS", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("token de GitHub", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{50,}")),
    ("token de Slack", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("llave de API de Google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("llave de Stripe", re.compile(r"\b[sr]k_(?:live|test)_[0-9A-Za-z]{20,}")),
    ("token de un túnel de Cloudflare", re.compile(r"\beyJhIjoi[A-Za-z0-9+/=]{40,}")),
    ("token JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("SECRET_KEY de Django generada por startproject", re.compile(r"django-insecure-[^\s'\"]{10,}")),
]
# Una dirección con usuario y contraseña (esquema://usuario:contraseña@servidor/base).
DIRECCION_CON_CLAVE = re.compile(r"\b[a-z][a-z0-9+.-]*://([^/\s:@'\"<>]+):([^/\s:@'\"<>]+)@[^\s'\"/<>]+")
# Un nombre de ajuste secreto (en MAYÚSCULAS: así no se confunden las contraseñas de prueba de los tests) con su valor, en un .env
# (NOMBRE=valor) o en código (NOMBRE = 'valor' o 'NOMBRE': 'valor').
NOMBRE_SECRETO = r"[A-Z0-9_]*(?:SECRET|PASSWORD|PASSWD|TOKEN|API_KEY|PRIVATE_KEY)[A-Z0-9_]*"
ASIGNACION_ENV = re.compile(rf"^\s*({NOMBRE_SECRETO})\s*=\s*([^\s#'\"]+)\s*(?:#.*)?$")
ASIGNACION_CODIGO = re.compile(rf"\b({NOMBRE_SECRETO})['\"]?\s*[=:]\s*(['\"])([^'\"\s]+)\2")
# Un valor que es un ejemplo, un molde o una referencia, no un secreto.
MARCAS_DE_EJEMPLO = (
    "pon-aqui", "pon_aqui", "ejemplo", "example", "changeme", "cambia", "xxx", "tu-", "tu_", "placeholder", "contraseña", "clave-de",
    "...", "<", ">", "${", "$(", "%(", "{{", "secreto-de-prueba", "no-es-un-secreto", "dummy", "la-clave-que",
)
# Archivos que nunca deben estar en Git, sea cual sea su contenido.
NOMBRES_PROHIBIDOS = (
    (re.compile(r"(^|/)\.env$"), "un archivo .env (los secretos van solo en la computadora o en el servidor)"),
    (re.compile(r"(^|/)\.env\.(?!example$)[^/]+$"), "un archivo .env.* (solo .env.example, sin valores reales, se sube)"),
    (re.compile(r"\.(pem|key|p12|pfx)$", re.IGNORECASE), "una llave o un certificado"),
    (re.compile(r"\.(dump|sql\.gz|sqlite3)$", re.IGNORECASE), "una copia de una base de datos"),
    (re.compile(r"(^|/)media/"), "un archivo subido por los usuarios (media/ es privada)"),
)


def es_de_ejemplo(valor):
    """¿Este valor es un molde o un ejemplo y no un secreto de verdad?"""
    minusculas = valor.lower()
    if len(set(valor)) <= 2:  # «aaaaaaaa», «12121212»
        return True
    return any(marca in minusculas for marca in MARCAS_DE_EJEMPLO)


def buscar_en_linea(linea):
    """Los nombres de las reglas que esta línea rompe, y el largo del valor de cada una (nunca el valor)."""
    hallazgos = []
    for nombre, patron in REGLAS_DE_FORMATO:
        encontrado = patron.search(linea)
        if encontrado:
            hallazgos.append((nombre, len(encontrado.group(0))))
    for encontrado in DIRECCION_CON_CLAVE.finditer(linea):
        if not es_de_ejemplo(encontrado.group(2)):
            hallazgos.append(("dirección con usuario y contraseña", len(encontrado.group(2))))
    for patron, grupo in ((ASIGNACION_ENV, 2), (ASIGNACION_CODIGO, 3)):
        for encontrado in patron.finditer(linea):
            valor = encontrado.group(grupo)
            if len(valor) >= 8 and not es_de_ejemplo(valor):
                hallazgos.append((f"valor real para {encontrado.group(1)}", len(valor)))
    return hallazgos


def buscar_en_texto(texto):
    """Lista de (número de línea, regla, largo del valor) de un texto."""
    return [(numero, regla, largo) for numero, linea in enumerate(texto.splitlines(), 1) for regla, largo in buscar_en_linea(linea)]


def nombre_prohibido(ruta):
    """Por qué esta ruta no debería estar en Git (o None si está bien)."""
    for patron, motivo in NOMBRES_PROHIBIDOS:
        if patron.search(ruta):
            return motivo
    return None


def _git(*argumentos):
    return subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True, text=True, check=True).stdout


def rutas_a_revisar():
    """Lo que Git sigue más lo que se subiría con el próximo `git add` (sin lo ignorado), como rutas desde la raíz del repositorio."""
    salida = _git("ls-files", "--cached", "--others", "--exclude-standard", "-z", "--full-name")
    return sorted(set(ruta for ruta in salida.split("\0") if ruta))


def revisar_archivos():
    problemas = []
    for ruta in rutas_a_revisar():
        archivo = (RAIZ / ruta) if (RAIZ / ruta).exists() else None
        motivo = nombre_prohibido(ruta)
        if motivo:
            problemas.append(f"{ruta}: es {motivo}")
        if archivo is None or not archivo.is_file() or archivo.stat().st_size > MAX_BYTES:
            continue
        try:
            texto = archivo.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binario (imágenes, fuentes): no se lee
        for numero, regla, largo in buscar_en_texto(texto):
            problemas.append(f"{ruta}:{numero}: {regla} ({largo} caracteres)")
    return problemas


def revisar_historial():
    """Cada línea agregada en cualquier commit de cualquier rama (lo que se borró después sigue en el historial)."""
    problemas = []
    commit = archivo = None
    salida = _git("log", "--all", "-p", "-U0", "--no-color", "--format=@@commit %h", "--no-renames")
    for linea in salida.splitlines():
        if linea.startswith("@@commit "):
            commit, archivo = linea.split()[1], None
        elif linea.startswith("+++ "):
            archivo = linea[6:] if linea.startswith("+++ b/") else None
        elif linea.startswith("+") and not linea.startswith("+++"):
            for regla, largo in buscar_en_linea(linea[1:]):
                problemas.append(f"commit {commit}, {archivo}: {regla} ({largo} caracteres)")
    for ruta in _git("log", "--all", "--name-only", "--no-color", "--format=").splitlines():
        motivo = nombre_prohibido(ruta) if ruta else None
        if motivo:
            problemas.append(f"el historial contiene {ruta}: es {motivo}")
    return sorted(set(problemas))


def main(argumentos):
    if "--historial" in argumentos:
        titulo, problemas = "el historial de Git", revisar_historial()
    else:
        titulo, problemas = "los archivos de Git", revisar_archivos()
    if problemas:
        print(f"SECRETOS POSIBLES en {titulo} (no se muestra el valor):")
        for problema in problemas:
            print(" -", problema)
        print("Si es un secreto de verdad: cámbialo YA en su servicio (docs/SECRETOS.md, «Si se filtra algo»); borrarlo de Git no basta.")
        return 1
    print(f"Sin secretos a la vista en {titulo}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
