"""El escáner de secretos (comprobar_secretos.py, etapa 49) y las defensas del repositorio: .gitignore y el molde .env.example.

Los «secretos» de las pruebas se arman al vuelo, por pedazos: si estuvieran escritos enteros, el propio escáner marcaría este archivo.
"""
import re
import subprocess
from pathlib import Path

import pytest

import comprobar_secretos as escaner

RAIZ = Path(__file__).resolve().parent.parent


def secretos_de_formato():
    """(nombre de la regla, una línea que la rompe)."""
    return [
        ("clave privada", "-----BEGIN " + "RSA PRIVATE KEY-----"),
        ("llave de acceso de AWS", "aws = '" + "AKIA" + "ABCDEFGHIJKLMNOP" + "'"),
        ("token de GitHub", "TOKEN_X: " + "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"),
        ("token de Slack", "hook = " + "xoxb-" + "1234567890-abcdefghij"),
        ("llave de API de Google", "k = " + "AIza" + "SyD3k9Qm7vT1xZ5bN8cL2wR6yU4hJ0fGaEi"),
        ("llave de Stripe", "pago = " + "sk_live_" + "4eC39HqLyjWDarjtT1zdp7dc"),
        ("token de un túnel de Cloudflare", "TUNEL " + "eyJhIjoi" + "NTBhYmNkZWYxMjM0NTY3ODkwYWJjZGVmMTIzNDU2Nzg5MGFiY2RlZg=="),
        ("token JWT", "Authorization: " + "eyJhbGciOiJIUzI1NiJ9" + "." + "eyJzdWIiOiIxMjM0NTY3ODkwIn0" + "." + "dBjftJeZ4CVPmB92K27uhbUJU1p1r"),
        ("SECRET_KEY de Django generada por startproject", "SECRET_KEY = 'django-" + "insecure-" + "abc123def456ghi789'"),
        ("dirección con usuario y contraseña", "DATABASE_URL = postgres://" + "admin:" + "Zq8vT3mK1x" + "@db.interno/base"),
    ]


@pytest.mark.parametrize("regla, linea", secretos_de_formato(), ids=[r for r, _ in secretos_de_formato()])
def test_un_secreto_con_formato_conocido_se_detecta(regla, linea):
    assert regla in [nombre for nombre, _ in escaner.buscar_en_linea(linea)]


@pytest.mark.parametrize("nombre", ["SECRET_KEY", "DB_PASSWORD", "ADMIN_PASSWD", "API_TOKEN", "STRIPE_API_KEY", "TUNEL_SECRET", "SSH_PRIVATE_KEY", "SECRET_KEY_FALLBACKS"])
def test_se_vigilan_todos_los_nombres_de_secretos_conocidos(nombre):
    assert escaner.buscar_en_linea(nombre + "=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5") == [(f"valor real para {nombre}", 20)]


@pytest.mark.parametrize("nombre", ["DEBUG", "ALLOWED_HOSTS", "SITIO_URL", "EMAIL_HOST", "DB_NAME"])
def test_un_ajuste_que_no_es_secreto_no_se_marca(nombre):
    assert escaner.buscar_en_linea(nombre + "=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5") == []


def test_una_contrasena_en_un_env_se_detecta():
    linea = "DB_PASSWORD=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5"
    assert escaner.buscar_en_linea(linea) == [("valor real para DB_PASSWORD", 20)]


def test_una_clave_secreta_en_codigo_con_comillas_se_detecta():
    linea = "    'PASSWORD': '" + "q8Zr2Lw9Tn4Vb7Xc" + "',"
    assert escaner.buscar_en_linea(linea) == [("valor real para PASSWORD", 16)]


def test_un_token_en_un_env_con_un_comentario_al_final_se_detecta():
    assert escaner.buscar_en_linea("API_TOKEN=" + "q8Zr2Lw9Tn4Vb7Xc" + "  # el de producción") == [("valor real para API_TOKEN", 16)]


@pytest.mark.parametrize("linea", [
    "SECRET_KEY=pon-aqui-una-clave-larga-y-secreta",  # el molde
    "DB_PASSWORD=pon-aqui-tu-contraseña",
    "EMAIL_HOST_PASSWORD=",  # vacío
    "SECRET_KEY=abc",  # demasiado corto para ser una clave
    "'PASSWORD': config('DB_PASSWORD'),",  # una referencia, no un valor
    "SECRET_KEY = os.environ['SECRET_KEY']",
    "password='clave-larga-de-un-usuario-de-prueba'",  # minúsculas: contraseñas de las pruebas
    "DB_PASSWORD=aaaaaaaaaaaa",  # un solo carácter repetido
    "URL = postgres://usuario:contraseña@servidor/base",
    "SECRET_KEY=<tu-clave-aqui-de-32-letras>",
    "TOKEN=${TOKEN_DEL_ENTORNO}",
])
def test_un_molde_o_una_referencia_no_se_marca(linea):
    assert escaner.buscar_en_linea(linea) == []


def test_el_aviso_dice_el_numero_de_linea_y_no_el_valor():
    valor = "q8Zr2Lw9Tn4Vb7Xc1Mk5"
    texto = "# nada\nDB_PASSWORD=" + valor + "\n"
    assert escaner.buscar_en_texto(texto) == [(2, "valor real para DB_PASSWORD", 20)]


@pytest.mark.parametrize("ruta", [
    ".env", "lms/.env", ".env.local", ".env.produccion", "claves/servidor.pem", "a/b/tunel.KEY", "firma.p12",
    "copias/cursosia.dump", "copia.sql.gz", "db.sqlite3", "media/comprobantes/pedido-1.pdf",
])
def test_estos_archivos_no_deben_estar_en_git(ruta):
    assert escaner.nombre_prohibido(ruta)


@pytest.mark.parametrize("ruta", [".env.example", "lms/.env.example", "static/img/logo.png", "docs/SECRETOS.md", "paginas/models.py", "environment.py"])
def test_estos_archivos_si_pueden_estar_en_git(ruta):
    assert escaner.nombre_prohibido(ruta) is None


# --- sobre un repositorio de verdad (uno temporal, con su propio historial) ---


GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t.t", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}


def git(carpeta, *argumentos):
    import os
    subprocess.run(["git", *argumentos], cwd=carpeta, check=True, capture_output=True, env={**os.environ, **GIT_ENV})


@pytest.fixture
def repositorio(tmp_path, monkeypatch):
    git(tmp_path, "init", "-q", "-b", "main")
    monkeypatch.setattr(escaner, "RAIZ", tmp_path)
    return tmp_path


def test_un_repositorio_limpio_no_da_hallazgos(repositorio):
    (repositorio / "hola.py").write_text("print('hola')\n")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "uno")
    assert escaner.revisar_archivos() == [] and escaner.revisar_historial() == []


def test_un_secreto_en_un_archivo_nuevo_sin_agregar_a_git_se_detecta(repositorio):
    (repositorio / "ajustes.txt").write_text("DB_PASSWORD=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n")
    assert escaner.revisar_archivos() == ["ajustes.txt:1: valor real para DB_PASSWORD (20 caracteres)"]


def test_un_archivo_binario_no_se_lee_ni_rompe_la_revision(repositorio):
    (repositorio / "imagen.png").write_bytes(b"\x89PNG\xff\xfe" + b"DB_PASSWORD=" + b"q8Zr2Lw9Tn4Vb7Xc1Mk5")
    assert escaner.revisar_archivos() == []


def test_un_archivo_enorme_no_se_lee(repositorio):
    (repositorio / "volcado.txt").write_text("DB_PASSWORD=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n" + "x" * 1_000_000)  # un poco más de 1 MB
    assert escaner.revisar_archivos() == []


def test_un_archivo_justo_bajo_el_limite_si_se_lee(repositorio):
    relleno = "x" * 999_900  # un poco menos de 1 MB
    (repositorio / "casi.txt").write_text("DB_PASSWORD=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n" + relleno)
    assert len(escaner.revisar_archivos()) == 1


def test_un_archivo_ignorado_por_git_no_se_revisa(repositorio):
    (repositorio / ".gitignore").write_text("local.txt\n")
    (repositorio / "local.txt").write_text("DB_PASSWORD=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n")
    assert escaner.revisar_archivos() == []


def test_un_env_se_marca_aunque_su_contenido_parezca_inofensivo(repositorio):
    (repositorio / ".env").write_text("DEBUG=True\n")
    assert len(escaner.revisar_archivos()) == 1 and ".env" in escaner.revisar_archivos()[0]


def test_un_secreto_que_se_borro_despues_sigue_en_el_historial(repositorio):
    (repositorio / "viejo.txt").write_text("SECRET_KEY=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "se coló")
    git(repositorio, "rm", "-q", "viejo.txt")
    git(repositorio, "commit", "-qm", "se borró")
    assert escaner.revisar_archivos() == []  # ya no está en los archivos…
    problemas = escaner.revisar_historial()  # …pero el historial lo recuerda
    assert len(problemas) == 1 and "viejo.txt" in problemas[0] and "SECRET_KEY" in problemas[0]


def test_un_archivo_prohibido_que_se_borro_despues_sigue_en_el_historial(repositorio):
    (repositorio / "copia.dump").write_bytes(b"PGDMP")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "una copia")
    git(repositorio, "rm", "-q", "copia.dump")
    git(repositorio, "commit", "-qm", "ya no")
    assert escaner.revisar_historial() == ["el historial contiene copia.dump: es una copia de una base de datos"]


def test_un_secreto_en_otra_rama_tambien_se_encuentra(repositorio):
    (repositorio / "a.txt").write_text("hola\n")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "base")
    git(repositorio, "checkout", "-q", "-b", "otra")
    (repositorio / "b.txt").write_text("API_TOKEN=" + "q8Zr2Lw9Tn4Vb7Xc1Mk5" + "\n")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "en otra rama")
    git(repositorio, "checkout", "-q", "main")
    assert len(escaner.revisar_historial()) == 1


def test_la_salida_nunca_muestra_el_valor_del_secreto(repositorio, capsys):
    valor = "q8Zr2Lw9Tn4Vb7Xc1Mk5"
    (repositorio / "x.txt").write_text("DB_PASSWORD=" + valor + "\n")
    assert escaner.main([]) == 1
    salida = capsys.readouterr().out
    assert valor not in salida and "x.txt:1" in salida and "20 caracteres" in salida


def test_sin_hallazgos_termina_bien_y_lo_dice(repositorio, capsys):
    assert escaner.main([]) == 0
    assert "Sin secretos a la vista en los archivos de Git." in capsys.readouterr().out


def test_con_historial_revisa_el_historial_y_lo_dice(repositorio, capsys):
    (repositorio / "hola.py").write_text("print('hola')\n")
    git(repositorio, "add", ".")
    git(repositorio, "commit", "-qm", "uno")
    assert escaner.main(["--historial"]) == 0
    assert "Sin secretos a la vista en el historial de Git." in capsys.readouterr().out


# --- el repositorio de verdad ---


def test_los_archivos_de_este_proyecto_no_tienen_secretos():
    assert escaner.revisar_archivos() == []


def test_el_historial_de_este_proyecto_no_tiene_secretos():
    assert escaner.revisar_historial() == []


# --- .gitignore y el molde ---


@pytest.mark.parametrize("ruta", [".env", ".env.local", ".env.produccion", "x.pem", "carpeta/tunel.key", "firma.p12", "cursosia.dump", "copia.sql.gz", "media/a.pdf", "db.sqlite3"])
def test_git_ignora_los_archivos_que_pueden_llevar_secretos(ruta):
    resultado = subprocess.run(["git", "check-ignore", "-q", "--no-index", ruta], cwd=RAIZ)  # --no-index: sin él, un archivo que Git ya sigue nunca «se ignora»
    assert resultado.returncode == 0, ruta


def test_git_no_ignora_el_molde_del_entorno():
    assert subprocess.run(["git", "check-ignore", "-q", "--no-index", ".env.example"], cwd=RAIZ).returncode == 1


def variables_que_lee_el_proyecto():
    nombres = set()
    for archivo in RAIZ.rglob("*.py"):
        partes = archivo.relative_to(RAIZ).parts
        if partes[0] in (".venv", "tests", "staticfiles", "curso", "media") or "migrations" in partes:
            continue
        nombres |= set(re.findall(r"\bconfig\(\s*['\"]([A-Z][A-Z0-9_]+)['\"]", archivo.read_text(encoding="utf-8")))
    return nombres


def test_el_molde_lista_cada_variable_que_el_proyecto_lee_del_entorno():
    molde = {linea.split("=", 1)[0] for linea in (RAIZ / ".env.example").read_text().splitlines() if re.match(r"^[A-Z][A-Z0-9_]+=", linea)}
    assert variables_que_lee_el_proyecto() - molde == set()


def test_el_molde_no_lista_variables_que_nadie_lee():
    molde = {linea.split("=", 1)[0] for linea in (RAIZ / ".env.example").read_text().splitlines() if re.match(r"^[A-Z][A-Z0-9_]+=", linea)}
    assert molde - variables_que_lee_el_proyecto() == set()


def test_el_buscador_de_variables_encuentra_las_de_settings():
    assert {"SECRET_KEY", "DB_PASSWORD", "USAR_HTTPS", "EMAIL_HOST_PASSWORD"} <= variables_que_lee_el_proyecto()
