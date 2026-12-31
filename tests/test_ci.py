"""La revisión automática de GitHub (.github/workflows/pruebas.yml, etapa 58): que exista, que corra la rutina de siempre y que no lleve secretos de verdad."""
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FLUJO = (RAIZ / ".github" / "workflows" / "pruebas.yml").read_text(encoding="utf-8")


def test_corre_la_rutina_de_verificacion_de_siempre():
    assert "- run: ./verificar.sh" in FLUJO


def disparadores():
    """Las claves que están directamente bajo `on:` (sin expresiones regulares con repeticiones anidadas: una así se colgó una vez al no encontrar nada)."""
    lineas = FLUJO.splitlines()
    inicio = lineas.index("on:")
    claves = []
    for linea in lineas[inicio + 1:]:
        if linea.strip().startswith("#") or not linea.strip():
            continue
        if not linea.startswith(" "):  # volvió a la izquierda: terminó el bloque
            break
        if len(linea) - len(linea.lstrip()) == 2:
            claves.append(linea.strip().rstrip(":"))
    return claves


def test_por_ahora_solo_corre_a_mano_hasta_que_la_cuenta_de_github_este_al_dia():
    """La primera ejecución automática no empezó por un bloqueo de facturación de la cuenta de GitHub: así no manda un correo de fallo en cada subida."""
    assert disparadores() == ["workflow_dispatch"]


def test_explica_como_volver_a_activarla_en_cada_cambio():
    assert "billing issue" in FLUJO and "pull_request:" in FLUJO and "#     push:" in FLUJO


def test_baja_el_historial_completo_para_revisar_los_secretos_de_todo_el_pasado():
    assert "fetch-depth: 0" in FLUJO


def test_usa_la_misma_version_de_python_y_de_postgresql_que_el_proyecto():
    assert 'python-version: "3.13"' in FLUJO and "image: postgres:17" in FLUJO


def test_espera_a_que_postgresql_este_listo_antes_de_empezar():
    assert "--health-cmd" in FLUJO and "pg_isready" in FLUJO


def test_instala_las_dependencias_fijadas_del_proyecto():
    assert "pip install -r requirements.txt" in FLUJO


def test_solo_puede_leer_el_repositorio():
    assert re.search(r"permissions:\s*\n\s+contents: read", FLUJO)


def test_no_tiene_limite_infinito_de_tiempo():
    assert re.search(r"timeout-minutes: \d+", FLUJO)


def test_los_valores_del_entorno_son_de_mentira_y_lo_dicen():
    assert "MENTIRA" in FLUJO
    for linea in FLUJO.splitlines():
        if re.match(r"\s*(SECRET_KEY|DB_PASSWORD|POSTGRES_PASSWORD):", linea):
            assert "clave-de-prueba" in linea, linea


def test_las_variables_que_pone_son_las_que_lee_el_proyecto():
    for variable in ("SECRET_KEY", "DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT"):
        assert re.search(rf"^\s+{variable}:", FLUJO, re.MULTILINE), variable
    molde = (RAIZ / ".env.example").read_text()
    for variable in ("SECRET_KEY", "DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT"):
        assert f"\n{variable}=" in "\n" + molde


def test_no_publica_ni_toca_ningun_servidor():
    assert not re.search(r"\b(ssh|scp|rsync|sitio actualizar|sudo|secrets\.)", FLUJO)
