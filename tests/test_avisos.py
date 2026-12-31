"""El correo del error 500 (config/avisos.py, etapa 55; docs/MONITOREO.md): solo lo necesario, sin secretos, sin bloquear y sin inundar."""
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.core import mail

from config import avisos
from paginas.models import AjustesSitio

RAIZ = Path(__file__).resolve().parent.parent
DUENO = "dueno@example.com"


@pytest.fixture
def manejador(monkeypatch):
    """El manejador de verdad (el que `settings.LOGGING` conectó), limpio y mandando el correo en el momento en vez de en otro hilo."""
    instancia = next(h for h in logging.getLogger("django.request").handlers if isinstance(h, avisos.AvisoDeErrores))
    instancia._ultimo, instancia._callados = None, 0
    monkeypatch.setattr(avisos.AvisoDeErrores, "EN_HILO", False)
    return instancia


@pytest.fixture
def avisando(settings, manejador):
    settings.AVISOS_DE_ERRORES = [DUENO]
    return manejador


@pytest.fixture
def se_cae_el_sitio(monkeypatch):
    """Todo pedido con página falla con un error 500 (la plantilla 500 no usa la base, así que se ve)."""
    def fallar(cls):
        raise ZeroDivisionError("a propósito")
    monkeypatch.setattr(AjustesSitio, "cargar", classmethod(fallar))


@pytest.fixture
def cliente(client):
    client.raise_request_exception = False
    return client


# --- el aviso ---


@pytest.mark.django_db
def test_un_error_500_manda_un_correo_al_dueno(cliente, avisando, se_cae_el_sitio):
    assert cliente.get("/contacto/").status_code == 500
    correo = mail.outbox[0]
    assert len(mail.outbox) == 1 and correo.to == [DUENO] and correo.cc == [] and correo.bcc == [] and correo.from_email == "cursosia@localhost"


@pytest.mark.django_db
def test_el_asunto_dice_el_sitio_el_metodo_y_la_direccion(cliente, avisando, se_cae_el_sitio):
    cliente.get("/contacto/")
    assert mail.outbox[0].subject == "[testserver] Error 500: GET /contacto/"


@pytest.mark.django_db
def test_el_cuerpo_dice_cuando_que_pedido_y_que_error(cliente, avisando, se_cae_el_sitio):
    cliente.get("/contacto/")
    cuerpo = mail.outbox[0].body
    assert "Pedido:   GET /contacto/" in cuerpo and "Error:    ZeroDivisionError: a propósito" in cuerpo
    assert "Quién:    sin sesión" in cuerpo and "Cuándo:" in cuerpo and "Traza" in cuerpo and "journalctl" in cuerpo


@pytest.mark.django_db
def test_sin_destinatarios_no_se_manda_nada(cliente, manejador, se_cae_el_sitio, settings):
    settings.AVISOS_DE_ERRORES = []
    assert cliente.get("/contacto/").status_code == 500
    assert mail.outbox == [] and manejador._ultimo is None and manejador._callados == 0  # ni siquiera arrancó la pausa de 10 minutos


@pytest.mark.django_db
def test_un_404_no_manda_correo(cliente, avisando):
    assert cliente.get("/esta-pagina-no-existe/").status_code == 404
    assert mail.outbox == []


@pytest.mark.django_db
def test_un_host_no_permitido_no_manda_correo(cliente, avisando, settings):
    settings.ALLOWED_HOSTS = ["solo-este.example"]
    assert cliente.get("/", HTTP_HOST="otro.example").status_code == 400
    assert mail.outbox == []


@pytest.mark.django_db
def test_el_error_sigue_saliendo_en_el_registro_del_servidor(cliente, avisando, se_cae_el_sitio, caplog):
    with caplog.at_level(logging.ERROR, logger="django.request"):
        cliente.get("/contacto/")
    assert any("Internal Server Error" in r.getMessage() for r in caplog.records)


# --- lo que NO se manda ---


@pytest.mark.django_db
def test_no_se_manda_la_cookie_de_sesion_ni_lo_que_va_despues_del_signo_de_pregunta(cliente, avisando, se_cae_el_sitio):
    cliente.cookies["sessionid"] = "SECRETO-DE-SESION-123"
    cliente.get("/contacto/?clave=CLAVE-EN-LA-DIRECCION")
    completo = mail.outbox[0].subject + mail.outbox[0].body
    assert "SECRETO-DE-SESION-123" not in completo and "CLAVE-EN-LA-DIRECCION" not in completo and "sessionid" not in completo


@pytest.mark.django_db
def test_no_se_mandan_los_datos_del_formulario(cliente, avisando, se_cae_el_sitio):
    cliente.post("/contacto/", {"nombre": "Ana", "correo": "ana@example.com", "mensaje": "MENSAJE-PRIVADO-DE-ANA-1234"})
    completo = mail.outbox[0].subject + mail.outbox[0].body
    assert "MENSAJE-PRIVADO-DE-ANA-1234" not in completo and "ana@example.com" not in completo


@pytest.mark.django_db
def test_si_hay_sesion_solo_dice_el_numero_de_usuario_nunca_el_nombre_ni_el_correo(cliente, avisando, se_cae_el_sitio, alumno):
    alumno.email = "ana@example.com"
    alumno.save()
    cliente.force_login(alumno)
    cliente.get("/cuenta/")
    cuerpo = mail.outbox[0].body
    assert f"Quién:    usuario n.º {alumno.pk}" in cuerpo and "ana@example.com" not in cuerpo and "Ana" not in cuerpo.split("Quién:")[1].split("\n")[0]


@pytest.mark.parametrize("ruta, esperada", [
    ("/recuperar/MQ/abc-123456789/", "/recuperar/…"),
    ("/recuperar/", "/recuperar/"),
    ("/recuperar/enviado/", "/recuperar/…"),
    ("/cursos/python/", "/cursos/python/"),
    ("/pedidos/3/", "/pedidos/3/"),
])
def test_el_enlace_secreto_de_recuperar_la_contrasena_se_tapa(ruta, esperada):
    assert avisos.ruta_segura(ruta) == esperada


def test_el_aviso_no_menciona_la_clave_del_enlace(manejador):
    class Peticion:
        method, path, user = "GET", "/recuperar/MQ/clave-secreta-del-enlace/", None
        def get_host(self):
            return "lms.example.com"
    registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "Internal Server Error", None, None)
    registro.request = Peticion()
    asunto, cuerpo = avisos.AvisoDeErrores._redactar(registro, 0)
    assert "clave-secreta-del-enlace" not in asunto + cuerpo and "/recuperar/…" in asunto


def test_un_mensaje_de_error_larguisimo_se_recorta():
    try:
        raise ValueError("x" * 5000)
    except ValueError:
        import sys as _sys
        registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "m", None, _sys.exc_info())
    _, cuerpo = avisos.AvisoDeErrores._redactar(registro, 0)
    assert "x" * 301 not in cuerpo.split("Error:")[1].split("\n")[0]
    assert len(cuerpo) < 8000


def test_una_traza_larguisima_conserva_el_final_donde_esta_el_error(monkeypatch):
    monkeypatch.setattr(avisos, "LARGO_MAXIMO_DE_LA_TRAZA", 300)  # un límite chico para que una traza normal ya lo pase
    def a(): b()
    def b(): c()
    def c(): d()
    def d(): e()
    def e(): raise ValueError("EL-ERROR-DE-VERDAD")
    try:
        a()
    except ValueError:
        import sys as _sys
        registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "m", None, _sys.exc_info())
    import traceback as _tb
    assert len("".join(_tb.format_exception(*registro.exc_info))) > 450  # la prueba de verdad se pasa del límite
    _, cuerpo = avisos.AvisoDeErrores._redactar(registro, 0)
    traza = cuerpo.split("Traza (sin los valores de las variables):\n")[1].split("\n\nEl detalle completo")[0]
    assert len(traza) <= 300 and traza.rstrip().endswith("ValueError: EL-ERROR-DE-VERDAD")


def test_los_limites_por_defecto_del_aviso():
    assert (avisos.PAUSA, avisos.LARGO_MAXIMO_DE_LA_TRAZA, avisos.LARGO_MAXIMO_DEL_MENSAJE) == (600, 6000, 300)


def test_si_la_base_de_datos_no_contesta_saber_quien_era_no_impide_el_aviso():
    """Lo encontró la prueba en una máquina con la base caída: el usuario de la sesión se lee de la base, y ese error mataba el aviso."""
    class Usuario:
        @property
        def is_authenticated(self):
            raise RuntimeError("la base de datos no contesta")

    class Peticion:
        method, path, user = "GET", "/cuenta/", Usuario()
        def get_host(self):
            return "lms.example.com"
    registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "Internal Server Error", None, None)
    registro.request = Peticion()
    asunto, cuerpo = avisos.AvisoDeErrores._redactar(registro, 0)
    assert "Quién:    no se pudo saber (probablemente la base de datos no contesta)" in cuerpo and asunto == "[lms.example.com] Error 500: GET /cuenta/"


@pytest.mark.django_db
def test_con_la_base_caida_y_una_cookie_de_sesion_el_aviso_sale_igual(cliente, avisando, se_cae_el_sitio, monkeypatch):
    def sin_base(*args, **kwargs):
        raise RuntimeError("no hay base de datos")
    monkeypatch.setattr("django.contrib.auth.middleware.get_user", sin_base)
    cliente.cookies["sessionid"] = "una-sesion-cualquiera"
    assert cliente.get("/contacto/").status_code == 500
    assert len(mail.outbox) == 1 and "no se pudo saber" in mail.outbox[0].body


@pytest.mark.parametrize("codigo, esperado", [(503, "Error 503"), (500, "Error 500"), (None, "Error 500")])
def test_el_asunto_dice_el_codigo_real_del_error(codigo, esperado):
    registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "m", None, None)
    if codigo is not None:
        registro.status_code = codigo
    asunto, _ = avisos.AvisoDeErrores._redactar(registro, 0)
    assert esperado in asunto


def test_sin_detalle_el_aviso_igual_se_arma():
    registro = logging.LogRecord("django.request", logging.ERROR, "x", 1, "m", None, None)
    asunto, cuerpo = avisos.AvisoDeErrores._redactar(registro, 0)
    assert "(no hay detalle)" in cuerpo and asunto.startswith("[el sitio] Error 500")


# --- no inunda ---


@pytest.mark.django_db
def test_dos_errores_seguidos_mandan_un_solo_correo(cliente, avisando, se_cae_el_sitio):
    cliente.get("/contacto/")
    cliente.get("/contacto/")
    cliente.get("/preguntas/")
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_pasados_diez_minutos_vuelve_a_avisar_y_cuenta_los_que_se_callaron(cliente, avisando, se_cae_el_sitio, monkeypatch):
    reloj = {"t": 1000.0}
    monkeypatch.setattr(avisos.time, "monotonic", lambda: reloj["t"])
    cliente.get("/contacto/")
    cliente.get("/contacto/")
    cliente.get("/contacto/")  # dos callados
    reloj["t"] += 599
    cliente.get("/contacto/")
    assert len(mail.outbox) == 1
    reloj["t"] += 2
    cliente.get("/contacto/")
    assert len(mail.outbox) == 2 and "3 error(es) más" in mail.outbox[1].body


@pytest.mark.django_db
def test_el_conteo_de_callados_vuelve_a_cero_despues_de_cada_aviso(cliente, avisando, se_cae_el_sitio, monkeypatch):
    reloj = {"t": 1000.0}
    monkeypatch.setattr(avisos.time, "monotonic", lambda: reloj["t"])
    cliente.get("/contacto/")
    cliente.get("/contacto/")  # uno callado
    reloj["t"] += 601
    cliente.get("/contacto/")  # segundo aviso: «1 error(es) más»
    reloj["t"] += 601
    cliente.get("/contacto/")  # tercer aviso: no se calló ninguno desde el segundo
    assert "1 error(es) más" in mail.outbox[1].body and "error(es) más" not in mail.outbox[2].body


@pytest.mark.django_db
def test_el_primer_correo_no_dice_que_se_callaron_otros(cliente, avisando, se_cae_el_sitio):
    cliente.get("/contacto/")
    assert "error(es) más" not in mail.outbox[0].body


# --- no bloquea ni rompe ---


@pytest.mark.django_db
def test_por_defecto_el_correo_sale_en_otro_hilo_y_no_en_el_pedido(cliente, settings, monkeypatch, se_cae_el_sitio):
    settings.AVISOS_DE_ERRORES = [DUENO]
    instancia = next(h for h in logging.getLogger("django.request").handlers if isinstance(h, avisos.AvisoDeErrores))
    instancia._ultimo, instancia._callados = None, 0
    assert avisos.AvisoDeErrores.EN_HILO is True
    hilos = []

    class HiloFalso:
        def __init__(self, target, args, daemon):
            hilos.append((target, args, daemon))
        def start(self):
            pass
    monkeypatch.setattr(avisos.threading, "Thread", HiloFalso)
    cliente.get("/contacto/")
    assert mail.outbox == [] and len(hilos) == 1 and hilos[0][2] is True
    hilos[0][0](*hilos[0][1])  # lo que haría el hilo
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_si_el_servidor_de_correo_falla_el_error_500_se_sirve_igual(cliente, avisando, se_cae_el_sitio, monkeypatch, capsys):
    def fallar(self, mensajes):
        if not self.fail_silently:  # como el SMTP de verdad: con fail_silently=True se traga el error y nadie se entera
            raise OSError("servidor de correo caído")
        return 0
    monkeypatch.setattr("django.core.mail.backends.locmem.EmailBackend.send_messages", fallar)
    respuesta = cliente.get("/contacto/")
    assert respuesta.status_code == 500
    assert "no se pudo mandar el correo del error 500: servidor de correo caído" in capsys.readouterr().err


# --- la configuración ---


def ajustes_con(**entorno):
    base = {k: v for k, v in os.environ.items() if k != "AVISOS_DE_ERRORES"}
    codigo = "import json, os; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); from django.conf import settings; print(json.dumps(settings.AVISOS_DE_ERRORES))"
    salida = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env={**base, **entorno}, capture_output=True, text=True)
    assert salida.returncode == 0, salida.stderr
    return json.loads(salida.stdout.strip().splitlines()[-1])


def test_por_defecto_no_hay_destinatarios():
    assert ajustes_con() == []


def test_los_destinatarios_salen_del_entorno_separados_por_comas():
    assert ajustes_con(AVISOS_DE_ERRORES="a@example.com, b@example.com") == ["a@example.com", "b@example.com"]


def test_el_manejador_esta_conectado_al_registro_de_los_pedidos():
    assert any(isinstance(h, avisos.AvisoDeErrores) for h in logging.getLogger("django.request").handlers)


def test_el_error_sigue_llegando_tambien_a_la_salida_de_errores_del_servidor():
    """El correo es ADEMÁS del registro (journald), no en su lugar: el aviso se pierde si falla el correo, el registro no."""
    pedidos = logging.getLogger("django.request")
    assert pedidos.propagate is True
    django = logging.getLogger("django")
    assert any(isinstance(h, logging.StreamHandler) and getattr(h, "stream", None) is not None for h in django.handlers)
