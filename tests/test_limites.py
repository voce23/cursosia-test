"""El límite de intentos (etapa 50; cuentas/limites.py, docs/SEGURIDAD.md): entrar, el panel, recuperar la contraseña, crear cuenta y contacto.

Los números (5 por usuario y 20 por IP al entrar; 3 y 10 al recuperar; 10 al crear cuenta; 5 al contactar) están escritos aquí a propósito, no leídos
del código: si alguien los cambia, estas pruebas lo dicen.
"""
import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth import authenticate, get_user_model
from django.core import mail
from django.core.exceptions import PermissionDenied
from django.test import Client
from django.db.models import F
from django.utils import timezone

from cuentas import limites
from cuentas.admin import IntentoAdmin
from cuentas.models import Intento
from paginas.models import MensajeContacto

RAIZ = Path(__file__).resolve().parent.parent
CLAVE = "clave-de-prueba-123"
IP_A = "203.0.113.7"
IP_B = "203.0.113.8"

pytestmark = pytest.mark.django_db


def entrar(client, usuario="ana", clave="mal", ip=IP_A):
    return client.post("/entrar/", {"username": usuario, "password": clave}, REMOTE_ADDR=ip)


def equivocarse(client, veces, usuario="ana", ip=IP_A):
    for _ in range(veces):
        assert entrar(client, usuario, "mal", ip).status_code == 200


def quien_esta_dentro(client):
    return client.get("/cuenta/").status_code == 200


def envejecer(minutos):
    """Como si todos los intentos hubieran ocurrido hace `minutos` minutos más."""
    Intento.objects.update(creado=F("creado") - timedelta(minutes=minutos))


# --- entrar: por usuario ---


def test_cinco_contrasenas_equivocadas_bloquean_hasta_la_correcta(client, alumno):
    equivocarse(client, 5)
    respuesta = entrar(client, clave=CLAVE)
    assert respuesta.status_code == 429
    assert not quien_esta_dentro(client)


def test_cuatro_equivocadas_y_la_correcta_si_entra(client, alumno):
    equivocarse(client, 4)
    assert entrar(client, clave=CLAVE).status_code == 302
    assert quien_esta_dentro(client)


def test_lo_bloqueado_dice_cuanto_esperar_y_responde_429(client, alumno):
    equivocarse(client, 5)
    respuesta = entrar(client, clave=CLAVE)
    assert respuesta.status_code == 429
    assert 880 <= int(respuesta["Retry-After"]) <= 900
    assert "espera 15 minutos" in respuesta.content.decode()


def test_el_mensaje_de_bloqueo_ofrece_recuperar_la_contrasena(client, alumno):
    equivocarse(client, 5)
    assert "¿Olvidaste tu contraseña?" in entrar(client, clave=CLAVE).content.decode()


def test_pasados_quince_minutos_se_puede_volver_a_entrar(client, alumno):
    equivocarse(client, 5)
    envejecer(16)
    assert entrar(client, clave=CLAVE).status_code == 302


def test_a_los_catorce_minutos_sigue_bloqueado(client, alumno):
    equivocarse(client, 5)
    envejecer(14)
    assert entrar(client, clave=CLAVE).status_code == 429


def test_bloquear_a_un_usuario_no_bloquea_a_otro_desde_otra_conexion(client, alumno):
    get_user_model().objects.create_user(username="beto", password=CLAVE)
    equivocarse(client, 5)
    assert entrar(client, "beto", CLAVE, ip=IP_B).status_code == 302


def test_el_bloqueo_de_un_usuario_vale_desde_cualquier_conexion(client, alumno):
    equivocarse(client, 5, ip=IP_A)
    assert entrar(client, clave=CLAVE, ip=IP_B).status_code == 429


@pytest.mark.parametrize("variantes", [["Ana", "ANA", " ana ", "aNa", "ana"], ["ana", "ana ", "ANA\t", "Ana", " ANA"]])
def test_escribir_el_usuario_con_otras_mayusculas_o_espacios_no_evita_el_limite(client, alumno, variantes):
    for variante in variantes:
        entrar(client, variante, "mal")
    assert entrar(client, "ana", CLAVE).status_code == 429


def test_lo_que_se_rechaza_por_estar_bloqueado_no_alarga_la_espera(client, alumno):
    equivocarse(client, 5)
    for _ in range(3):
        entrar(client, clave=CLAVE)
    assert Intento.objects.filter(accion="entrar").count() == 5


def test_entrar_bien_borra_los_fallos_del_usuario_de_su_contador(client, alumno):
    equivocarse(client, 4)
    client.post("/salir/")
    entrar(client, clave=CLAVE)
    client.post("/salir/")
    equivocarse(client, 4)
    assert entrar(client, clave=CLAVE).status_code == 302


def test_entrar_bien_no_borra_los_intentos_de_la_ip(client, alumno):
    equivocarse(client, 4)
    entrar(client, clave=CLAVE)
    assert Intento.objects.filter(accion="entrar", ip=IP_A).count() == 4


def test_un_usuario_que_no_existe_tambien_cuenta(client):
    for _ in range(5):
        entrar(client, "nadie", "mal")
    assert Intento.objects.filter(accion="entrar").count() == 5
    assert entrar(client, "nadie", "mal").status_code == 429


# --- entrar: por IP ---


def test_veinte_equivocadas_de_una_conexion_la_bloquean_aunque_sean_de_usuarios_distintos(client, alumno):
    for numero in range(20):
        entrar(client, f"persona{numero}", "mal")
    assert entrar(client, clave=CLAVE).status_code == 429  # ni «ana» con su contraseña buena: la conexión se pasó


def test_diecinueve_equivocadas_de_una_conexion_todavia_no_la_bloquean(client, alumno):
    for numero in range(19):
        entrar(client, f"persona{numero}", "mal")
    assert entrar(client, clave=CLAVE).status_code == 302


def test_el_bloqueo_de_una_conexion_no_alcanza_a_otra(client, alumno):
    for numero in range(20):
        entrar(client, f"persona{numero}", "mal")
    assert entrar(client, clave=CLAVE, ip=IP_B).status_code == 302


def test_entrar_bien_a_una_cuenta_propia_no_limpia_los_fallos_de_la_conexion(client, alumno):
    for numero in range(19):
        entrar(client, f"persona{numero}", "mal")
    assert entrar(client, clave=CLAVE).status_code == 302  # una cuenta propia, desde la misma conexión
    client.post("/salir/")
    entrar(client, "otra", "mal")  # el intento 20
    assert entrar(client, clave=CLAVE).status_code == 429


def test_sin_una_ip_conocida_no_se_limita_por_ip_pero_si_por_usuario(client, alumno):
    for numero in range(25):
        assert entrar(client, f"persona{numero}", "mal", ip="").status_code == 200
    equivocarse(client, 5, ip="")
    assert entrar(client, clave=CLAVE, ip="").status_code == 429


# --- lo que se guarda ---


def test_se_guarda_una_huella_y_nunca_el_usuario_escrito(client, alumno):
    entrar(client, "ana", "mal")
    fila = Intento.objects.get()
    assert fila.clave == limites.clave_de("ana")
    assert len(fila.clave) == 64 and "ana" not in fila.clave


def test_una_contrasena_pegada_en_el_cuadro_del_usuario_no_queda_guardada(client):
    secreto = "pegue-aqui-mi-contrasena-por-error"
    entrar(client, secreto, "x")
    guardado = json.dumps(list(Intento.objects.values()), default=str)
    assert secreto not in guardado


def test_la_huella_ignora_mayusculas_y_espacios_y_cambia_con_la_clave_secreta(settings):
    assert limites.clave_de(" Ana ") == limites.clave_de("ana")
    antes = limites.clave_de("ana")
    settings.SECRET_KEY = "clave-de-prueba-otra-0123456789-abcdefghijklmnop"
    assert limites.clave_de("ana") != antes


def test_un_texto_vacio_no_tiene_huella():
    assert limites.clave_de("") is None and limites.clave_de("   ") is None and limites.clave_de(None) is None


def test_el_intento_guarda_la_accion_y_la_ip(client, alumno):
    entrar(client)
    fila = Intento.objects.get()
    assert (fila.accion, fila.ip) == ("entrar", IP_A)


# --- el panel de administración también queda protegido ---


def test_el_panel_tambien_bloquea_tras_cinco_contrasenas_equivocadas(client):
    get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE)
    for _ in range(5):
        client.post("/admin/login/", {"username": "dueno", "password": "mal", "next": "/admin/"}, REMOTE_ADDR=IP_A)
    respuesta = client.post("/admin/login/", {"username": "dueno", "password": CLAVE, "next": "/admin/"}, REMOTE_ADDR=IP_A)
    assert respuesta.status_code == 200  # se queda en el formulario
    assert client.get("/admin/").status_code == 302  # y no hay sesión


def test_en_el_panel_lo_que_se_rechaza_por_estar_bloqueado_tampoco_se_anota(client):
    get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE)
    for _ in range(5):
        client.post("/admin/login/", {"username": "dueno", "password": "mal", "next": "/admin/"}, REMOTE_ADDR=IP_A)
    for _ in range(3):
        client.post("/admin/login/", {"username": "dueno", "password": CLAVE, "next": "/admin/"}, REMOTE_ADDR=IP_A)
        client.post("/admin/login/", {"username": "dueno", "password": "mal", "next": "/admin/"}, REMOTE_ADDR=IP_A)
    assert Intento.objects.filter(accion="entrar").count() == 5


def test_el_panel_deja_entrar_a_quien_no_se_paso(client):
    get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE)
    for _ in range(4):
        client.post("/admin/login/", {"username": "dueno", "password": "mal", "next": "/admin/"}, REMOTE_ADDR=IP_A)
    assert client.post("/admin/login/", {"username": "dueno", "password": CLAVE, "next": "/admin/"}, REMOTE_ADDR=IP_A).status_code == 302


def test_el_acceso_bloqueado_lanza_permission_denied_y_no_prueba_la_contrasena(rf, alumno):
    peticion = rf.post("/entrar/", REMOTE_ADDR=IP_A)
    for _ in range(5):
        limites.registrar("entrar", peticion, "ana")
    from cuentas.backends import ConLimite
    with pytest.raises(PermissionDenied):
        ConLimite().authenticate(peticion, username="ana", password=CLAVE)
    assert getattr(peticion, "_intento_bloqueado", False) is True


def test_authenticate_de_django_devuelve_none_cuando_esta_bloqueado(rf, alumno):
    peticion = rf.post("/entrar/", REMOTE_ADDR=IP_A)
    for _ in range(5):
        limites.registrar("entrar", peticion, "ana")
    assert authenticate(peticion, username="ana", password=CLAVE) is None


def test_authenticate_sin_peticion_no_mira_el_limite(alumno):
    assert authenticate(username="ana", password=CLAVE) == alumno


# --- apagar los límites ---


def test_con_los_limites_apagados_no_se_anota_ni_se_bloquea(client, alumno, settings):
    settings.LIMITAR_INTENTOS = False
    equivocarse(client, 8)
    assert Intento.objects.count() == 0
    assert entrar(client, clave=CLAVE).status_code == 302


def test_al_apagar_los_limites_lo_que_ya_estaba_anotado_deja_de_bloquear(client, alumno, settings):
    equivocarse(client, 5)
    assert entrar(client, clave=CLAVE).status_code == 429  # está bloqueado…
    settings.LIMITAR_INTENTOS = False
    assert entrar(client, clave=CLAVE).status_code == 302  # …y al apagar el interruptor, ya no


# --- de dónde sale la IP ---


def test_sin_cabecera_configurada_se_usa_la_ip_del_pedido_y_se_ignora_la_cabecera(rf):
    peticion = rf.get("/", REMOTE_ADDR=IP_A, HTTP_CF_CONNECTING_IP="198.51.100.9")
    assert limites.ip_del_cliente(peticion) == IP_A  # si no, cualquiera elegiría su IP escribiendo una cabecera


def test_con_la_cabecera_de_cloudflare_se_usa_esa_ip(rf, settings):
    settings.CABECERA_IP_CLIENTE = "CF-Connecting-IP"
    peticion = rf.get("/", REMOTE_ADDR="", HTTP_CF_CONNECTING_IP="198.51.100.9")
    assert limites.ip_del_cliente(peticion) == "198.51.100.9"


def test_la_cabecera_manda_sobre_la_ip_del_pedido(rf, settings):
    settings.CABECERA_IP_CLIENTE = "CF-Connecting-IP"
    peticion = rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_CF_CONNECTING_IP="198.51.100.9")
    assert limites.ip_del_cliente(peticion) == "198.51.100.9"


def test_una_cabecera_que_no_es_una_ip_se_ignora(rf, settings):
    settings.CABECERA_IP_CLIENTE = "CF-Connecting-IP"
    peticion = rf.get("/", REMOTE_ADDR=IP_A, HTTP_CF_CONNECTING_IP="no-soy-una-ip")
    assert limites.ip_del_cliente(peticion) == IP_A


def test_sin_cabecera_y_sin_ip_del_pedido_no_hay_ip(rf, settings):
    settings.CABECERA_IP_CLIENTE = "CF-Connecting-IP"
    assert limites.ip_del_cliente(rf.get("/", REMOTE_ADDR="")) is None


def test_una_ipv6_se_agrupa_por_su_bloque_64(rf):
    uno = limites.ip_del_cliente(rf.get("/", REMOTE_ADDR="2001:db8:1:2:aaaa:bbbb:cccc:dddd"))
    otro = limites.ip_del_cliente(rf.get("/", REMOTE_ADDR="2001:db8:1:2:1111:2222:3333:4444"))
    distinto = limites.ip_del_cliente(rf.get("/", REMOTE_ADDR="2001:db8:1:3::1"))
    assert uno == otro == "2001:db8:1:2::" and distinto == "2001:db8:1:3::"


def test_la_cabecera_se_lee_en_el_formato_de_django(client, alumno, settings):
    settings.CABECERA_IP_CLIENTE = "CF-Connecting-IP"
    client.post("/entrar/", {"username": "ana", "password": "mal"}, REMOTE_ADDR="", HTTP_CF_CONNECTING_IP="198.51.100.9")
    assert Intento.objects.get().ip == "198.51.100.9"


# --- los números y el entorno ---


def ajustes_con(**entorno):
    base = {k: v for k, v in os.environ.items() if k not in ("ENTRAR_MAX_POR_USUARIO", "ENTRAR_MAX_POR_IP", "ENTRAR_VENTANA_MINUTOS", "LIMITAR_INTENTOS", "CABECERA_IP_CLIENTE")}
    codigo = "import json, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); from django.conf import settings; print(json.dumps([settings.LIMITES_DE_INTENTOS, settings.LIMITAR_INTENTOS, settings.CABECERA_IP_CLIENTE]))"
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env={**base, **entorno}, capture_output=True, text=True)
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def test_los_limites_por_defecto_son_los_acordados():
    limites_, limitar, cabecera = ajustes_con()
    assert limites_ == {"entrar": [900, 5, 20], "recuperar": [3600, 3, 10], "registro": [3600, None, 10], "contacto": [3600, None, 5]}
    assert limitar is True and cabecera == ""


def test_los_numeros_de_entrar_se_cambian_desde_el_entorno():
    limites_, _, _ = ajustes_con(ENTRAR_MAX_POR_USUARIO="2", ENTRAR_MAX_POR_IP="7", ENTRAR_VENTANA_MINUTOS="30")
    assert limites_["entrar"] == [1800, 2, 7]


def test_los_limites_se_apagan_y_la_cabecera_se_elige_desde_el_entorno():
    _, limitar, cabecera = ajustes_con(LIMITAR_INTENTOS="False", CABECERA_IP_CLIENTE=" CF-Connecting-IP ")
    assert limitar is False and cabecera == "CF-Connecting-IP"


# --- cuánto hay que esperar, y cuánto se guarda ---


def anotar(accion, minutos_atras, ip=IP_A, identificador="ana"):
    Intento.objects.create(accion=accion, clave=limites.clave_de(identificador) or "", ip=ip, creado=timezone.now() - timedelta(minutes=minutos_atras))


def test_la_espera_es_hasta_que_venza_el_primer_intento_que_sobra(rf):
    for edad in (14, 12, 10, 8, 6, 4, 2):  # 7 intentos en 15 minutos con un máximo de 5: el 3.º más viejo (10 min) debe vencer
        anotar("entrar", edad)
    espera = limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_B), "ana")
    assert 298 <= espera <= 301


def test_con_justo_el_maximo_hay_que_esperar_a_que_venza_el_mas_viejo(rf):
    for edad in (14, 10, 8, 6, 4):
        anotar("entrar", edad)
    assert 58 <= limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_B), "ana") <= 61


def test_un_intento_menos_que_el_maximo_no_espera(rf):
    for edad in (14, 10, 8, 6):
        anotar("entrar", edad)
    assert limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_B), "ana") == 0


def test_los_intentos_fuera_de_la_ventana_no_cuentan(rf):
    for edad in (16, 17, 18, 19, 20):
        anotar("entrar", edad)
    assert limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_B), "ana") == 0


def test_los_intentos_de_otra_accion_no_cuentan(rf):
    for edad in (1, 2, 3, 4, 5):
        anotar("recuperar", edad)
    assert limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_B), "ana") == 0


def test_la_espera_es_la_mayor_entre_la_del_usuario_y_la_de_la_ip(rf):
    for edad in (14, 14, 14, 14, 14):  # el usuario: 5 intentos, vence el más viejo en ~1 minuto
        anotar("entrar", edad, ip=IP_B, identificador="ana")
    for numero, edad in enumerate([13] * 20):  # la IP: 20 intentos de otros usuarios, vence en ~2 minutos
        anotar("entrar", edad, ip=IP_A, identificador=f"p{numero}")
    espera = limites.segundos_de_espera("entrar", rf.get("/", REMOTE_ADDR=IP_A), "ana")
    assert 118 <= espera <= 121


def test_registrar_borra_lo_de_mas_de_un_dia_y_conserva_lo_reciente(rf):
    anotar("entrar", 25 * 60)
    anotar("entrar", 23 * 60)
    limites.registrar("entrar", rf.get("/", REMOTE_ADDR=IP_A), "ana")
    assert Intento.objects.count() == 2


def test_dicho_para_una_persona():
    assert [limites.dicho_para_una_persona(s) for s in (1, 60, 61, 300, 899, 900, 3600, 3601, 7300)] == [
        "menos de un minuto", "menos de un minuto", "2 minutos", "5 minutos", "15 minutos", "15 minutos", "1 hora", "2 horas", "3 horas"]


# --- recuperar la contraseña ---


def pedir_recuperar(client, correo="ana@example.com", ip=IP_A):
    return client.post("/recuperar/", {"email": correo}, REMOTE_ADDR=ip)


@pytest.fixture
def ana_con_correo(alumno):
    alumno.email = "ana@example.com"
    alumno.save()
    return alumno


def test_el_tercer_pedido_de_recuperar_manda_correo_y_el_cuarto_no(client, ana_con_correo):
    for _ in range(4):
        pedir_recuperar(client)
    assert len(mail.outbox) == 3


def test_cuando_esta_bloqueado_la_respuesta_es_la_misma_de_siempre(client, ana_con_correo):
    normal = pedir_recuperar(client)
    for _ in range(3):
        bloqueado = pedir_recuperar(client)
    assert (bloqueado.status_code, bloqueado["Location"]) == (normal.status_code, normal["Location"]) == (302, "/recuperar/enviado/")


def test_un_correo_sin_cuenta_cuenta_igual_y_responde_igual(client, ana_con_correo):
    for _ in range(4):
        respuesta = pedir_recuperar(client, "nadie@example.com")
    assert respuesta.status_code == 302 and respuesta["Location"] == "/recuperar/enviado/"
    assert Intento.objects.filter(accion="recuperar").count() == 3  # el cuarto ya estaba bloqueado: no se anotó


def test_el_correo_con_otras_mayusculas_cuenta_como_el_mismo(client, ana_con_correo):
    for correo in ("ana@example.com", "ANA@example.com", " Ana@Example.com"):
        pedir_recuperar(client, correo)
    pedir_recuperar(client, "ana@example.com")
    assert len(mail.outbox) == 3


def test_otro_correo_desde_la_misma_conexion_sigue_funcionando_hasta_diez(client, ana_con_correo):
    for numero in range(9):
        pedir_recuperar(client, f"otro{numero}@example.com")
    pedir_recuperar(client)
    assert len(mail.outbox) == 1  # el de ana (el décimo de la conexión); los otros no tienen cuenta


def test_diez_pedidos_de_una_conexion_la_bloquean_para_cualquier_correo(client, ana_con_correo):
    for numero in range(10):
        pedir_recuperar(client, f"otro{numero}@example.com")
    pedir_recuperar(client)
    assert len(mail.outbox) == 0


def test_el_correo_bloqueado_vale_desde_otra_conexion(client, ana_con_correo):
    for _ in range(3):
        pedir_recuperar(client)
    pedir_recuperar(client, ip=IP_B)
    assert len(mail.outbox) == 3


def test_una_hora_despues_se_puede_volver_a_pedir(client, ana_con_correo):
    for _ in range(3):
        pedir_recuperar(client)
    envejecer(61)
    pedir_recuperar(client)
    assert len(mail.outbox) == 4


def test_un_formulario_invalido_de_recuperar_no_cuenta(client):
    for _ in range(5):
        client.post("/recuperar/", {"email": "esto-no-es-un-correo"}, REMOTE_ADDR=IP_A)
    assert Intento.objects.count() == 0


# --- crear cuenta ---


def datos_de_registro(numero):
    return {"username": f"persona{numero}", "email": f"persona{numero}@example.com", "password1": "Una-clave-larga-9x!", "password2": "Una-clave-larga-9x!", "acepto": "on"}


def test_la_cuenta_numero_once_desde_la_misma_conexion_se_rechaza(client):
    for numero in range(10):
        client.post("/registro/", datos_de_registro(numero), REMOTE_ADDR=IP_A)
        client.post("/salir/")
    respuesta = client.post("/registro/", datos_de_registro(10), REMOTE_ADDR=IP_A)
    assert respuesta.status_code == 429
    assert get_user_model().objects.count() == 10
    assert not get_user_model().objects.filter(username="persona10").exists()


def test_el_rechazo_de_registro_dice_cuanto_esperar(client):
    for numero in range(11):
        respuesta = client.post("/registro/", datos_de_registro(numero), REMOTE_ADDR=IP_A)
        client.post("/salir/")
    assert 3500 <= int(respuesta["Retry-After"]) <= 3600
    assert "Se crearon demasiadas cuentas desde tu conexión. Espera 1 hora" in respuesta.content.decode()


def test_diez_intentos_de_registro_si_pasan(client):
    for numero in range(10):
        assert client.post("/registro/", datos_de_registro(numero), REMOTE_ADDR=IP_A).status_code == 302
        client.post("/salir/")


def test_los_intentos_de_registro_con_errores_tambien_cuentan(client):
    for _ in range(10):
        client.post("/registro/", {"username": "x"}, REMOTE_ADDR=IP_A)
    assert client.post("/registro/", datos_de_registro(1), REMOTE_ADDR=IP_A).status_code == 429


def test_otra_conexion_puede_crear_su_cuenta(client):
    for numero in range(10):
        client.post("/registro/", {"username": "x"}, REMOTE_ADDR=IP_A)
    assert client.post("/registro/", datos_de_registro(1), REMOTE_ADDR=IP_B).status_code == 302


def test_ver_el_formulario_de_registro_no_cuenta(client):
    for _ in range(15):
        assert client.get("/registro/", REMOTE_ADDR=IP_A).status_code == 200


# --- contacto ---

MENSAJE = {"nombre": "Ana Quispe", "correo": "ana@example.com", "mensaje": "Hola, quisiera saber cuándo abren las inscripciones."}


def escribir(client, ip=IP_A, **cambios):
    return client.post("/contacto/", {**MENSAJE, **cambios}, REMOTE_ADDR=ip)


def test_el_sexto_mensaje_seguido_de_una_conexion_no_se_guarda(client):
    for _ in range(5):
        assert escribir(client).status_code == 302
    respuesta = escribir(client)
    assert respuesta.status_code == 429
    assert MensajeContacto.objects.count() == 5


def test_el_rechazo_de_contacto_avisa_conserva_lo_escrito_y_dice_cuanto_esperar(client):
    for _ in range(5):
        escribir(client)
    respuesta = escribir(client, mensaje="Este es mi mensaje número seis, que no se guardó.")
    html = respuesta.content.decode()
    assert "Enviaste varios mensajes seguidos. Espera 1 hora" in html
    assert "Este es mi mensaje número seis" in html
    assert 3500 <= int(respuesta["Retry-After"]) <= 3600


def test_el_mensaje_rechazado_no_le_avisa_al_dueno(client, django_capture_on_commit_callbacks):
    get_user_model().objects.create_superuser(username="dueno", email="dueno@example.com", password=CLAVE)
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(5):
            escribir(client)
    assert len(mail.outbox) == 5  # los cinco primeros sí le avisaron: si no, esta prueba no probaría nada
    with django_capture_on_commit_callbacks(execute=True):
        escribir(client)
    assert len(mail.outbox) == 5


def test_otra_conexion_puede_escribir(client):
    for _ in range(5):
        escribir(client)
    assert escribir(client, ip=IP_B).status_code == 302


def test_los_mensajes_con_errores_no_cuentan(client):
    for _ in range(8):
        escribir(client, mensaje="corto")
    assert Intento.objects.count() == 0
    assert escribir(client).status_code == 302


def test_sin_ip_conocida_el_contacto_no_se_limita(client):
    for _ in range(7):
        assert escribir(client, ip="").status_code == 302


# --- el panel del dueño ---


@pytest.fixture
def dueno_en_sesion(client):
    dueno = get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE)
    client.force_login(dueno)
    return client


def test_el_dueno_ve_los_intentos_con_la_huella_corta_y_no_la_completa(dueno_en_sesion, alumno):
    entrar(Client(), "ana", "mal")
    html = dueno_en_sesion.get("/admin/cuentas/intento/").content.decode()
    huella = limites.clave_de("ana")
    assert huella[:8] + "…" in html and huella not in html and IP_A in html


def ips_encontradas(respuesta):
    """Las IP de las filas que el panel devolvió (el texto de la página repite lo que se buscó: no sirve para comprobar el resultado)."""
    return [intento.ip for intento in respuesta.context["cl"].result_list]


def test_el_panel_busca_por_usuario_aunque_solo_se_guarde_la_huella(dueno_en_sesion, alumno):
    entrar(Client(), "ana", "mal")
    entrar(Client(), "beto", "mal", ip=IP_B)
    assert ips_encontradas(dueno_en_sesion.get("/admin/cuentas/intento/?q=Ana")) == [IP_A]


def test_el_panel_busca_por_ip(dueno_en_sesion, alumno):
    entrar(Client(), "ana", "mal")
    entrar(Client(), "beto", "mal", ip=IP_B)
    assert ips_encontradas(dueno_en_sesion.get(f"/admin/cuentas/intento/?q={IP_B}")) == [IP_B]


def test_el_panel_no_falla_con_una_busqueda_que_no_es_ip_ni_usuario_conocido(dueno_en_sesion):
    assert dueno_en_sesion.get("/admin/cuentas/intento/?q=algo-raro").status_code == 200


def test_desbloquear_borra_todo_lo_del_usuario_y_de_su_ip(dueno_en_sesion, client, alumno):
    otro = Client()
    equivocarse(otro, 5)
    assert entrar(Client(), clave=CLAVE).status_code == 429
    elegido = Intento.objects.filter(accion="entrar").first()
    respuesta = dueno_en_sesion.post("/admin/cuentas/intento/", {"action": "desbloquear", "_selected_action": [elegido.pk]}, follow=True)
    assert "se borraron 5 intento(s)" in respuesta.content.decode()
    assert entrar(Client(), clave=CLAVE).status_code == 302


def test_desbloquear_no_toca_a_otros_usuarios_ni_otras_conexiones(dueno_en_sesion, alumno):
    get_user_model().objects.create_user(username="beto", password=CLAVE)
    equivocarse(Client(), 3, "ana", IP_A)
    equivocarse(Client(), 3, "beto", IP_B)
    elegido = Intento.objects.filter(ip=IP_A).first()
    dueno_en_sesion.post("/admin/cuentas/intento/", {"action": "desbloquear", "_selected_action": [elegido.pk]})
    assert Intento.objects.count() == 3 and not Intento.objects.filter(ip=IP_A).exists()


def test_desbloquear_por_la_ip_quita_tambien_a_los_otros_usuarios_de_esa_conexion(dueno_en_sesion, alumno):
    for numero in range(4):
        entrar(Client(), f"persona{numero}", "mal")
    elegido = Intento.objects.first()
    dueno_en_sesion.post("/admin/cuentas/intento/", {"action": "desbloquear", "_selected_action": [elegido.pk]})
    assert Intento.objects.count() == 0


def test_la_accion_desbloquear_se_vuelve_a_comprobar_dentro(rf, alumno):
    anotar("entrar", 1)
    peticion = rf.post("/")
    peticion.user = alumno  # sin ser dueño
    with pytest.raises(PermissionDenied):
        IntentoAdmin(Intento, None).desbloquear(peticion, Intento.objects.all())
    assert Intento.objects.count() == 1


def test_un_instructor_no_entra_a_los_intentos(client):
    from cursos.roles import GRUPO_INSTRUCTOR
    from django.contrib.auth.models import Group
    instructor = get_user_model().objects.create_user(username="profe", password=CLAVE, is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    client.force_login(instructor)
    assert client.get("/admin/cuentas/intento/").status_code == 403


def test_el_menu_del_panel_ofrece_los_intentos_al_dueno_y_no_a_un_instructor(client):
    from cursos.roles import GRUPO_INSTRUCTOR
    from django.contrib.auth.models import Group
    dueno = get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE)
    instructor = get_user_model().objects.create_user(username="profe", password=CLAVE, is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    client.force_login(dueno)
    assert "/admin/cuentas/intento/" in client.get("/admin/").content.decode()
    client.force_login(instructor)
    assert "/admin/cuentas/intento/" not in client.get("/admin/").content.decode()


def test_desbloquear_una_fila_sin_huella_no_borra_las_filas_sin_huella_de_otras_conexiones(dueno_en_sesion):
    Intento.objects.create(accion="entrar", clave="", ip=IP_A)  # alguien que entró bien: su huella se quitó, la IP queda
    Intento.objects.create(accion="entrar", clave="", ip=IP_B)
    elegido = Intento.objects.get(ip=IP_A)
    dueno_en_sesion.post("/admin/cuentas/intento/", {"action": "desbloquear", "_selected_action": [elegido.pk]})
    assert list(Intento.objects.values_list("ip", flat=True)) == [IP_B]


def test_nadie_puede_agregar_ni_editar_intentos_a_mano(dueno_en_sesion):
    anotar("entrar", 1)
    assert dueno_en_sesion.get("/admin/cuentas/intento/add/").status_code == 403
    fila = Intento.objects.get()
    assert dueno_en_sesion.post(f"/admin/cuentas/intento/{fila.pk}/change/", {"accion": "contacto"}).status_code == 403
    fila.refresh_from_db()
    assert fila.accion == "entrar"
