"""publicar.sh (etapa 53; docs/PUBLICAR.md): publica paso a paso y PARA en el primer problema.

Se prueba el guion de verdad (bash), en un repositorio temporal con su propio «origin», con un `ssh` falso y con la verificación y el ensayo
reemplazados por programas de mentira que dejan una línea en un registro: así se ve QUÉ se llamó y EN QUÉ ORDEN, sin tocar ningún servidor.
"""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t.t", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}


def git(carpeta, *argumentos):
    return subprocess.run(["git", *argumentos], cwd=carpeta, check=True, capture_output=True, text=True, env={**os.environ, **GIT_ENV}).stdout.strip()


@pytest.fixture
def proyecto(tmp_path):
    """Un «lms» de mentira: un repositorio con su origin, el guion de verdad, y programas falsos (ssh, verificar y ensayo) que anotan lo que se les pide."""
    origin = tmp_path / "origin.git"
    repo = tmp_path / "lms"
    falsos = tmp_path / "falsos"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "remote", "add", "origin", str(origin))
    shutil.copy(RAIZ / "publicar.sh", repo / "publicar.sh")
    (repo / "publicar.sh").chmod(0o755)
    (repo / "hola.txt").write_text("uno\n")
    (repo / "verificar.sh").write_text('#!/usr/bin/env bash\necho "verificar-por-defecto" >> "$REGISTRO"\nexit 0\n')
    (repo / "verificar.sh").chmod(0o755)
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "uno")
    git(repo, "push", "-q", "origin", "main")
    falsos.mkdir()
    registro = tmp_path / "registro.txt"
    (falsos / "ssh").write_text('#!/usr/bin/env bash\necho "ssh $*" >> "$REGISTRO"\n[[ "$*" == *actualizar* && "${FALLA:-}" == actualizar ]] && exit 1\nexit 0\n')
    (falsos / "verificar").write_text('#!/usr/bin/env bash\necho "verificar" >> "$REGISTRO"\n[ "${FALLA:-}" = verificar ] && exit 1\nexit 0\n')
    (falsos / "ensayo").write_text('#!/usr/bin/env bash\necho "ensayo $*" >> "$REGISTRO"\n[ "${FALLA:-}" = ensayo ] && exit 1\nexit 0\n')
    (falsos / "python").write_text('#!/usr/bin/env bash\necho "python-por-defecto $*" >> "$REGISTRO"\nexit 0\n')
    for nombre in ("ssh", "verificar", "ensayo", "python"):
        (falsos / nombre).chmod(0o755)

    class Proyecto:
        carpeta = repo
        ruta_origin = origin

        def publicar(self, *argumentos, falla="", opciones="", por_defecto=False):
            entorno = {**os.environ, **GIT_ENV, "REGISTRO": str(registro), "FALLA": falla, "PATH": f"{falsos}:{os.environ['PATH']}", "PUBLICAR_SSH_OPCIONES": opciones}
            if not por_defecto:  # por defecto el guion corre ./verificar.sh y «python comprobar_sitio.py»: aquí son los programas falsos de arriba
                entorno.update({"PUBLICAR_VERIFICAR": str(falsos / "verificar"), "PUBLICAR_ENSAYO": f"{falsos / 'ensayo'}"})
            return subprocess.run(["bash", str(repo / "publicar.sh"), *argumentos], cwd=repo, env=entorno, capture_output=True, text=True)

        @property
        def llamadas(self):
            return registro.read_text().splitlines() if registro.exists() else []

    return Proyecto()


def todo_bien(p):
    return p.publicar("servidor", "lms.ejemplo.com")


# --- el camino feliz ---


def test_publicar_la_rama_main_pasa_los_cinco_pasos_y_lo_dice(proyecto):
    resultado = todo_bien(proyecto)
    assert resultado.returncode == 0, resultado.stderr
    assert "PUBLICADO: cursosia está en main (lms.ejemplo.com)" in resultado.stdout


def test_los_pasos_van_en_orden_verificar_actualizar_ensayo(proyecto):
    todo_bien(proyecto)
    nombres = [linea.split()[0] + (" " + linea.split()[1] if linea.startswith("ssh") and "actualizar" in linea else "") for linea in proyecto.llamadas]
    assert [n for n in nombres if n in ("verificar", "ssh servidor", "ensayo")][0] == "verificar"
    assert proyecto.llamadas[0] == "verificar"
    assert "sudo -n sitio actualizar cursosia main" in proyecto.llamadas[1]
    assert proyecto.llamadas[-1].startswith("ensayo ")


def test_el_servidor_recibe_el_sitio_y_la_referencia_pedidos(proyecto):
    git(proyecto.carpeta, "tag", "v1")
    git(proyecto.carpeta, "push", "-q", "origin", "v1")
    proyecto.publicar("miservidor", "lms.ejemplo.com", "v1", "otrositio")
    assert "ssh miservidor sudo -n sitio actualizar otrositio v1" in proyecto.llamadas


def test_el_ensayo_se_pide_con_el_dominio_y_como_si_llegara_por_https(proyecto):
    todo_bien(proyecto)
    ensayo = proyecto.llamadas[-1]
    assert "--host lms.ejemplo.com --https" in ensayo and "http://127.0.0.1:" in ensayo


def test_el_ensayo_va_por_un_tunel_de_ssh_al_puerto_80_del_servidor(proyecto):
    todo_bien(proyecto)
    tunel = [linea for linea in proyecto.llamadas if "-N -L" in linea]
    assert len(tunel) == 1 and re.search(r" -f -N -L 127\.0\.0\.1:\d+:127\.0\.0\.1:80 ", tunel[0]) and tunel[0].endswith("servidor")


def test_por_defecto_corre_la_verificacion_del_proyecto_y_el_recorrido_de_ensayo_de_python(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", por_defecto=True)
    assert resultado.returncode == 0, resultado.stderr
    assert proyecto.llamadas[0] == "verificar-por-defecto"
    assert re.fullmatch(r"python-por-defecto comprobar_sitio\.py http://127\.0\.0\.1:\d+ --host lms\.ejemplo\.com --https", proyecto.llamadas[-1])


def test_las_opciones_de_ssh_se_pasan_a_todas_las_llamadas(proyecto):
    proyecto.publicar("servidor", "lms.ejemplo.com", opciones="-p 2222 -i /llave")
    llamadas_ssh = [linea for linea in proyecto.llamadas if linea.startswith("ssh")]
    assert len(llamadas_ssh) == 2 and all("-p 2222 -i /llave" in linea for linea in llamadas_ssh)


def test_publicar_una_etiqueta_subida_estando_en_ella_funciona(proyecto):
    git(proyecto.carpeta, "tag", "video-1")
    git(proyecto.carpeta, "push", "-q", "origin", "video-1")
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "video-1")
    assert resultado.returncode == 0 and "etiqueta video-1" in resultado.stdout


# --- lo que lo detiene ---


def sin_tocar_nada(p):
    return p.llamadas == []


def test_sin_argumentos_muestra_como_se_usa_y_no_llama_a_nadie(proyecto):
    resultado = proyecto.publicar()
    assert resultado.returncode == 1 and "Uso, con el entorno activo" in resultado.stdout and sin_tocar_nada(proyecto)


def test_sin_dominio_tambien_muestra_el_uso(proyecto):
    resultado = proyecto.publicar("servidor")
    assert resultado.returncode == 1 and "Uso, con el entorno activo" in resultado.stdout and sin_tocar_nada(proyecto)


@pytest.mark.parametrize("sitio", ["Mayusculas", "con espacio", "1numero", "x", "a;rm", "demasiadolargoparaunsitioquenoexiste"])
def test_un_nombre_de_sitio_raro_se_rechaza_antes_de_llamar_a_ssh(proyecto, sitio):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "main", sitio)
    assert resultado.returncode == 1 and "el nombre del sitio no es válido" in resultado.stderr and sin_tocar_nada(proyecto)


def test_un_nombre_de_sitio_de_2_y_de_20_caracteres_es_valido(proyecto):
    assert proyecto.publicar("servidor", "lms.ejemplo.com", "main", "ab").returncode == 0
    assert proyecto.publicar("servidor", "lms.ejemplo.com", "main", "a" + "b" * 19).returncode == 0


def test_un_nombre_de_sitio_de_21_caracteres_no_es_valido(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "main", "a" + "b" * 20)
    assert resultado.returncode == 1 and "el nombre del sitio no es válido" in resultado.stderr


@pytest.mark.parametrize("ref", ["main;ls", "a b", "$(x)", "`x`", "main && ls"])
def test_una_referencia_rara_se_rechaza_antes_de_llamar_a_ssh(proyecto, ref):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", ref)
    assert resultado.returncode == 1 and "la referencia tiene caracteres raros" in resultado.stderr and sin_tocar_nada(proyecto)


@pytest.mark.parametrize("dominio", ["lms.ejemplo.com;ls", "a b", "$(x)", "lms/ejemplo"])
def test_un_dominio_raro_se_rechaza_antes_de_llamar_a_ssh(proyecto, dominio):
    resultado = proyecto.publicar("servidor", dominio)
    assert resultado.returncode == 1 and "el dominio tiene caracteres raros" in resultado.stderr and sin_tocar_nada(proyecto)


def test_un_archivo_modificado_sin_guardar_lo_detiene(proyecto):
    (proyecto.carpeta / "hola.txt").write_text("cambiado\n")
    resultado = todo_bien(proyecto)
    assert resultado.returncode == 1 and "hay cambios sin guardar" in resultado.stderr and sin_tocar_nada(proyecto)


def test_un_archivo_nuevo_sin_agregar_tambien_lo_detiene(proyecto):
    (proyecto.carpeta / "nuevo.txt").write_text("x\n")
    resultado = todo_bien(proyecto)
    assert resultado.returncode == 1 and "hay cambios sin guardar" in resultado.stderr and sin_tocar_nada(proyecto)


def test_un_commit_que_no_se_subio_a_github_lo_detiene(proyecto):
    (proyecto.carpeta / "hola.txt").write_text("dos\n")
    git(proyecto.carpeta, "commit", "-qam", "dos")
    resultado = todo_bien(proyecto)
    assert resultado.returncode == 1 and "no son iguales" in resultado.stderr and sin_tocar_nada(proyecto)


def test_estar_atrasado_respecto_a_github_tambien_lo_detiene(proyecto, tmp_path):
    otra = tmp_path / "otra"
    git(tmp_path, "clone", "-q", str(proyecto.ruta_origin), str(otra))
    (otra / "hola.txt").write_text("de otra computadora\n")
    git(otra, "commit", "-qam", "otra")
    git(otra, "push", "-q", "origin", "main")
    resultado = todo_bien(proyecto)
    assert resultado.returncode == 1 and "no son iguales" in resultado.stderr and sin_tocar_nada(proyecto)


def test_una_etiqueta_que_solo_existe_aqui_lo_detiene(proyecto):
    git(proyecto.carpeta, "tag", "solo-aqui")
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "solo-aqui")
    assert resultado.returncode == 1 and "NO está en GitHub" in resultado.stderr and sin_tocar_nada(proyecto)


def test_una_etiqueta_distinta_aqui_y_en_github_lo_detiene(proyecto):
    git(proyecto.carpeta, "tag", "movil")
    git(proyecto.carpeta, "push", "-q", "origin", "movil")
    (proyecto.carpeta / "hola.txt").write_text("dos\n")
    git(proyecto.carpeta, "commit", "-qam", "dos")
    git(proyecto.carpeta, "push", "-q", "origin", "main")
    git(proyecto.carpeta, "tag", "-f", "movil")  # ahora apunta a otro commit que el de GitHub
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "movil")
    assert resultado.returncode == 1 and "apunta a cosas distintas" in resultado.stderr and sin_tocar_nada(proyecto)


def test_publicar_una_etiqueta_estando_parado_en_otro_lugar_lo_detiene(proyecto):
    git(proyecto.carpeta, "tag", "vieja")
    git(proyecto.carpeta, "push", "-q", "origin", "vieja")
    (proyecto.carpeta / "hola.txt").write_text("dos\n")
    git(proyecto.carpeta, "commit", "-qam", "dos")
    git(proyecto.carpeta, "push", "-q", "origin", "main")  # HEAD está en main (adelante de la etiqueta)
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "vieja")
    assert resultado.returncode == 1 and "estás parado en otro lugar" in resultado.stderr and sin_tocar_nada(proyecto)


def test_publicar_una_rama_estando_en_otra_lo_detiene(proyecto):
    git(proyecto.carpeta, "checkout", "-q", "-b", "trabajo")
    git(proyecto.carpeta, "checkout", "-q", "-b", "otra")
    git(proyecto.carpeta, "checkout", "-q", "trabajo")
    git(proyecto.carpeta, "push", "-q", "origin", "otra")
    git(proyecto.carpeta, "fetch", "-q", "origin")
    git(proyecto.carpeta, "checkout", "-q", "main")
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "otra")
    assert resultado.returncode == 1 and sin_tocar_nada(proyecto)


def test_una_referencia_que_no_existe_lo_detiene(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "no-existe")
    assert resultado.returncode == 1 and "no encuentro «no-existe»" in resultado.stderr and sin_tocar_nada(proyecto)


def test_si_la_verificacion_falla_no_se_toca_el_servidor(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", falla="verificar")
    assert resultado.returncode == 1 and "la verificación falló" in resultado.stderr and "No se tocó el servidor" in resultado.stderr
    assert proyecto.llamadas == ["verificar"]


def test_si_la_actualizacion_del_servidor_falla_no_corre_el_ensayo_y_dice_como_volver(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", falla="actualizar")
    assert resultado.returncode == 1 and "la actualización del servidor falló" in resultado.stderr
    assert "sudo sitio volver cursosia" in resultado.stderr
    assert not any(linea.startswith("ensayo") for linea in proyecto.llamadas)


def test_si_el_ensayo_encuentra_fallas_sale_con_error_y_dice_como_volver(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", falla="ensayo")
    assert resultado.returncode == 1 and "encontró fallas" in resultado.stderr and "YA está actualizado" in resultado.stderr
    assert "ssh -t servidor 'sudo sitio volver cursosia'" in resultado.stderr
    assert "PUBLICADO" not in resultado.stdout


def test_el_mensaje_de_volver_usa_el_sitio_pedido(proyecto):
    resultado = proyecto.publicar("servidor", "lms.ejemplo.com", "main", "otrositio", falla="ensayo")
    assert "sudo sitio volver otrositio" in resultado.stderr
