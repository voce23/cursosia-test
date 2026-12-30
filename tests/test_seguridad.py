"""Los ajustes de seguridad de producción (etapa 49; docs/SEGURIDAD.md).

`settings.py` se calcula al importarlo, así que cada prueba de ajustes lo lee en un proceso aparte con el entorno que quiere probar
(sin depender del .env de cada computadora).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from django.contrib.auth.tokens import default_token_generator
from django.test import override_settings

RAIZ = Path(__file__).resolve().parent.parent

CLAVE_FUERTE = "q8Zr2Lw9Tn4Vb7Xc1Mk5Hd3Gf6Sj0Pa9Ue2Yi8Ro4Wt7Nb1Ev5Cx3Zm6Lk0Qa"
ENTORNO_DE_PRODUCCION = {
    "DEBUG": "False", "SECRET_KEY": CLAVE_FUERTE, "ALLOWED_HOSTS": "lms.ejemplo.com", "USAR_HTTPS": "True",
    "CONFIAR_EN_PROXY": "True", "CSRF_TRUSTED_ORIGINS": "https://lms.ejemplo.com",
}
VARIABLES_DE_SEGURIDAD = ("DEBUG", "SECRET_KEY", "ALLOWED_HOSTS", "USAR_HTTPS", "HSTS_SEGUNDOS", "CONFIAR_EN_PROXY", "CSRF_TRUSTED_ORIGINS", "SECRET_KEY_FALLBACKS")


def entorno_de(**valores):
    """El entorno del proceso aparte: sin las variables de seguridad de esta computadora (que mande el valor por defecto) y con las pedidas."""
    entorno = {k: v for k, v in os.environ.items() if k not in VARIABLES_DE_SEGURIDAD}
    entorno["SECRET_KEY"] = CLAVE_FUERTE  # sin una clave settings.py no arranca; la mayoría de las pruebas no se fijan en ella
    entorno.update(valores)
    return entorno


def ajustes_con(nombres, **valores):
    codigo = "import json, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); from django.conf import settings; print(json.dumps({n: getattr(settings, n) for n in %r}))" % (list(nombres),)
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env=entorno_de(**valores), capture_output=True, text=True)
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def revisar_el_despliegue(**valores):
    """`manage.py check --deploy`: (código de salida, salida). Con --fail-level WARNING, un solo aviso lo hace fallar."""
    salida = subprocess.run([sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"], cwd=RAIZ, env=entorno_de(**valores), capture_output=True, text=True)
    return salida.returncode, salida.stdout + salida.stderr


# --- en producción ---


def test_con_la_configuracion_de_produccion_la_revision_de_despliegue_no_avisa_de_nada():
    codigo, salida = revisar_el_despliegue(**ENTORNO_DE_PRODUCCION)
    assert codigo == 0, salida
    assert "security.W" not in salida


def test_las_cookies_de_produccion_solo_viajan_cifradas():
    ajustes = ajustes_con(["SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE"], **ENTORNO_DE_PRODUCCION)
    assert ajustes == {"SESSION_COOKIE_SECURE": True, "CSRF_COOKIE_SECURE": True}


def test_el_navegador_recuerda_usar_https_una_hora_al_empezar():
    assert ajustes_con(["SECURE_HSTS_SECONDS"], **ENTORNO_DE_PRODUCCION)["SECURE_HSTS_SECONDS"] == 3600


def test_el_tiempo_de_hsts_se_sube_desde_el_entorno():
    assert ajustes_con(["SECURE_HSTS_SECONDS"], **ENTORNO_DE_PRODUCCION, HSTS_SEGUNDOS="31536000")["SECURE_HSTS_SECONDS"] == 31536000


def test_hsts_no_incluye_subdominios_ni_precarga():
    ajustes = ajustes_con(["SECURE_HSTS_INCLUDE_SUBDOMAINS", "SECURE_HSTS_PRELOAD"], **ENTORNO_DE_PRODUCCION, HSTS_SEGUNDOS="31536000")
    assert ajustes == {"SECURE_HSTS_INCLUDE_SUBDOMAINS": False, "SECURE_HSTS_PRELOAD": False}


def test_detras_de_nginx_se_confia_en_x_forwarded_proto():
    assert ajustes_con(["SECURE_PROXY_SSL_HEADER"], **ENTORNO_DE_PRODUCCION)["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]


def test_los_origenes_de_confianza_salen_del_entorno_uno_por_uno():
    valores = {**ENTORNO_DE_PRODUCCION, "CSRF_TRUSTED_ORIGINS": "https://lms.ejemplo.com, https://otro.ejemplo.com"}
    assert ajustes_con(["CSRF_TRUSTED_ORIGINS"], **valores)["CSRF_TRUSTED_ORIGINS"] == ["https://lms.ejemplo.com", "https://otro.ejemplo.com"]


def test_las_tres_revisiones_que_se_silencian_son_esas_tres_y_ninguna_mas():
    assert sorted(ajustes_con(["SILENCED_SYSTEM_CHECKS"])["SILENCED_SYSTEM_CHECKS"]) == ["security.W005", "security.W008", "security.W021"]


def test_una_clave_secreta_debil_si_hace_saltar_el_aviso():
    codigo, salida = revisar_el_despliegue(**{**ENTORNO_DE_PRODUCCION, "SECRET_KEY": "corta"})
    assert codigo != 0 and "security.W009" in salida


def test_depurar_en_produccion_si_hace_saltar_el_aviso():
    codigo, salida = revisar_el_despliegue(**{**ENTORNO_DE_PRODUCCION, "DEBUG": "True"})
    assert codigo != 0 and "security.W018" in salida


def test_sin_https_declarado_la_revision_avisa_de_las_cookies_y_de_hsts():
    """Sin USAR_HTTPS el sitio no se declara seguro: la revisión no debe quedar callada (las tres silenciadas no son esas)."""
    codigo, salida = revisar_el_despliegue(**{**ENTORNO_DE_PRODUCCION, "USAR_HTTPS": "False"})
    assert codigo != 0
    for aviso in ("security.W004", "security.W012", "security.W016"):
        assert aviso in salida, aviso


# --- en tu computadora ---


def test_sin_https_las_cookies_funcionan_por_http_y_no_hay_hsts():
    """En http://127.0.0.1:8000 una cookie «segura» no se guardaría y no podrías iniciar sesión."""
    ajustes = ajustes_con(["USAR_HTTPS", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE", "SECURE_HSTS_SECONDS"])
    assert ajustes == {"USAR_HTTPS": False, "SESSION_COOKIE_SECURE": False, "CSRF_COOKIE_SECURE": False, "SECURE_HSTS_SECONDS": 0}


def test_el_tiempo_de_hsts_no_cuenta_si_no_hay_https():
    assert ajustes_con(["SECURE_HSTS_SECONDS"], HSTS_SEGUNDOS="31536000")["SECURE_HSTS_SECONDS"] == 0


def test_por_defecto_no_se_confia_en_ningun_proxy():
    assert ajustes_con(["SECURE_PROXY_SSL_HEADER"])["SECURE_PROXY_SSL_HEADER"] is None


def test_por_defecto_no_hay_origenes_de_confianza_ni_claves_viejas():
    assert ajustes_con(["CSRF_TRUSTED_ORIGINS", "SECRET_KEY_FALLBACKS"]) == {"CSRF_TRUSTED_ORIGINS": [], "SECRET_KEY_FALLBACKS": []}


def test_las_cabeceras_de_siempre_estan_puestas_con_o_sin_https():
    ajustes = ajustes_con(["SECURE_CONTENT_TYPE_NOSNIFF", "SECURE_REFERRER_POLICY", "X_FRAME_OPTIONS"])
    assert ajustes == {"SECURE_CONTENT_TYPE_NOSNIFF": True, "SECURE_REFERRER_POLICY": "strict-origin-when-cross-origin", "X_FRAME_OPTIONS": "DENY"}


# --- rotar la SECRET_KEY (con una sesión y un enlace de verdad) ---

CLAVE_NUEVA = "n7Vc3Xb9Lk2Qw5Ez8Rt1Yu4Io6Pa0Sd3Fg7Hj9Km2Zx5Cv8Bn1Mq4We6Rt0Ty"


def test_cambiar_la_clave_sin_clave_vieja_cierra_la_sesion_de_todos(alumno_en_sesion):
    assert alumno_en_sesion.get("/cuenta/").status_code == 200
    with override_settings(SECRET_KEY=CLAVE_NUEVA, SECRET_KEY_FALLBACKS=[]):
        respuesta = alumno_en_sesion.get("/cuenta/")
    assert respuesta.status_code == 302 and respuesta.url.startswith("/entrar/")


def test_cambiar_la_clave_con_la_vieja_en_las_de_respaldo_conserva_la_sesion(alumno_en_sesion, settings):
    vieja = settings.SECRET_KEY
    with override_settings(SECRET_KEY=CLAVE_NUEVA, SECRET_KEY_FALLBACKS=[vieja]):
        assert alumno_en_sesion.get("/cuenta/").status_code == 200


def test_un_enlace_de_recuperar_contrasena_sobrevive_a_la_rotacion_con_la_clave_vieja_de_respaldo(alumno, settings):
    enlace = default_token_generator.make_token(alumno)
    with override_settings(SECRET_KEY=CLAVE_NUEVA, SECRET_KEY_FALLBACKS=[settings.SECRET_KEY]):
        assert default_token_generator.check_token(alumno, enlace)


def test_un_enlace_de_recuperar_contrasena_no_sobrevive_a_la_rotacion_sin_respaldo(alumno):
    enlace = default_token_generator.make_token(alumno)
    with override_settings(SECRET_KEY=CLAVE_NUEVA, SECRET_KEY_FALLBACKS=[]):
        assert not default_token_generator.check_token(alumno, enlace)


def test_las_claves_de_respaldo_salen_del_entorno_separadas_por_comas():
    assert ajustes_con(["SECRET_KEY_FALLBACKS"], SECRET_KEY_FALLBACKS="vieja-uno, vieja-dos")["SECRET_KEY_FALLBACKS"] == ["vieja-uno", "vieja-dos"]
