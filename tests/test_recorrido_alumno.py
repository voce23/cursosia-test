"""El recorrido de lanzamiento (recorrido_alumno.py, etapa 56): el camino completo de un alumno, contra un servidor de verdad levantado por las pruebas.

CREA datos de prueba: por eso exige --crear-datos-de-prueba. Estas pruebas miran lo que deja y que se queje cuando algo está mal.
"""
import io

import pytest
from django.contrib.auth import get_user_model
from PIL import Image

import recorrido_alumno as recorrido
from cursos.models import Curso, Inscripcion, Leccion, Modulo, Pedido

pytestmark = pytest.mark.django_db(transaction=True)  # el servidor corre en otro hilo: necesita ver lo que la prueba guarda
CLAVE_DUENO = "clave-del-dueno-123"


@pytest.fixture
def cursos(db):
    gratis = Curso.objects.create(titulo="Curso gratis", slug="gratis", resumen="x", publicado=True)
    pago = Curso.objects.create(titulo="Curso de pago", slug="de-pago", resumen="x", publicado=True, precio=49)
    for curso in (gratis, pago):
        modulo = Modulo.objects.create(curso=curso, titulo="Módulo", orden=1)
        Leccion.objects.create(modulo=modulo, titulo="Lección 1", orden=1, minutos=3)
    return gratis, pago


@pytest.fixture
def dueno(db):
    get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE_DUENO)
    return "dueno"


@pytest.fixture
def correr(live_server, capsys, monkeypatch):
    """Corre el recorrido contra el servidor de pruebas y devuelve (código de salida, lo que imprimió)."""
    def ejecutar(*extra, con_dueno=True, crear=True):
        if con_dueno:
            monkeypatch.setenv("CURSOSIA_DUENO", "dueno")
            monkeypatch.setenv("CURSOSIA_DUENO_CLAVE", CLAVE_DUENO)
        else:
            monkeypatch.delenv("CURSOSIA_DUENO", raising=False)
            monkeypatch.delenv("CURSOSIA_DUENO_CLAVE", raising=False)
        capsys.readouterr()
        codigo = recorrido.main([live_server.url, *(["--crear-datos-de-prueba"] if crear else []), *extra])
        return codigo, capsys.readouterr().out
    return ejecutar


def test_el_recorrido_completo_sale_bien_y_no_tiene_fallas(cursos, dueno, correr):
    codigo, salida = correr()
    assert codigo == 0, salida
    assert "0 fallas" in salida and "FALLA" not in salida


def test_recorre_cada_paso_del_alumno(cursos, dueno, correr):
    _, salida = correr()
    for paso in ("crear la cuenta", "«Mi cuenta» muestra a la persona", "«Inscribirme gratis» (POST)", "ve su lección con el botón", "marcar la lección como completada",
                 "«Comprar» (POST) crea el pedido", "muestra su código para la glosa", "subir una foto de comprobante", "queda «en revisión»",
                 "el alumno ve su propio comprobante", "el dueño aprueba el pago", "el alumno ve su pedido «aprobado»", "ENTRA a la lección del curso de pago"):
        assert paso in salida, paso


def test_comprueba_lo_que_no_debe_pasar(cursos, dueno, correr):
    _, salida = correr()
    for paso in ("un anónimo NO ve la lección", "otra persona con cuenta NO ve el pedido", "otra persona NO ve el comprobante", "un anónimo NO ve el pedido",
                 "sin pago aprobado, la lección del curso de pago NO se abre", "un archivo que no es una imagen o PDF se rechaza", "no duplica"):
        assert paso in salida, paso


def test_deja_la_cuenta_la_inscripcion_y_el_pedido_aprobado(cursos, dueno, correr):
    correr()
    alumnos = get_user_model().objects.filter(username__startswith="prueba-")
    assert alumnos.count() == 1 and get_user_model().objects.filter(username__startswith="curioso-").count() == 1
    assert Inscripcion.objects.filter(alumno=alumnos.get(), curso__slug="gratis").exists()
    pedido = Pedido.objects.get(alumno=alumnos.get())
    assert pedido.estado == "aprobado" and Inscripcion.objects.filter(alumno=alumnos.get(), curso__slug="de-pago", origen="pago").exists()


def test_sin_las_credenciales_del_dueno_avisa_y_no_aprueba(cursos, dueno, correr):
    codigo, salida = correr(con_dueno=False)
    assert codigo == 0 and "no se prueba la aprobación" in salida
    assert Pedido.objects.get().estado == "en_revision"


def test_sin_confirmar_que_crea_datos_no_hace_nada(cursos, dueno, correr):
    codigo, salida = correr(crear=False)
    assert codigo == 2 and "--crear-datos-de-prueba" in salida
    assert not get_user_model().objects.filter(username__startswith="prueba-").exists()


def test_sin_cursos_publicados_avisa_y_sigue(db, correr):
    codigo, salida = correr(con_dueno=False)
    assert codigo == 0 and "no hay un curso gratis publicado" in salida and "no hay un curso de pago publicado" in salida


def test_con_una_clave_de_dueno_equivocada_dice_fallo(cursos, dueno, live_server, capsys, monkeypatch):
    monkeypatch.setenv("CURSOSIA_DUENO", "dueno")
    monkeypatch.setenv("CURSOSIA_DUENO_CLAVE", "clave-equivocada")
    codigo = recorrido.main([live_server.url, "--crear-datos-de-prueba"])
    salida = capsys.readouterr().out
    assert codigo == 1 and "FALLA  el dueño entra con sus credenciales" in salida
    assert Pedido.objects.get().estado == "en_revision"


def test_si_el_sitio_deja_ver_el_comprobante_a_otra_persona_el_recorrido_lo_marca(cursos, dueno, live_server, capsys, monkeypatch):
    from cursos import views_pagos
    monkeypatch.setattr(views_pagos, "_pedido_visible", lambda request, pk: Pedido.objects.get(pk=pk))  # un descuido: cualquiera con cuenta ve cualquier pedido
    monkeypatch.setenv("CURSOSIA_DUENO", "dueno")
    monkeypatch.setenv("CURSOSIA_DUENO_CLAVE", CLAVE_DUENO)
    codigo = recorrido.main([live_server.url, "--crear-datos-de-prueba"])
    salida = capsys.readouterr().out
    assert codigo == 1 and "FALLA  otra persona con cuenta NO ve el pedido" in salida




def test_el_png_de_prueba_termina_con_su_trozo_final_exacto():
    assert recorrido.png_diminuto().endswith(b"\x00\x00\x00\x00IEND\xaeB`\x82")


def test_si_el_sitio_entrega_un_comprobante_que_no_es_el_que_se_subio_el_recorrido_lo_marca(cursos, dueno, live_server, capsys, monkeypatch):
    from django.http import HttpResponse
    from cursos import views_pagos
    monkeypatch.setattr(views_pagos, "FileResponse", lambda *a, **k: HttpResponse(b"NO-SOY-UN-PNG", content_type="image/png"))
    monkeypatch.setenv("CURSOSIA_DUENO", "dueno")
    monkeypatch.setenv("CURSOSIA_DUENO_CLAVE", CLAVE_DUENO)
    codigo = recorrido.main([live_server.url, "--crear-datos-de-prueba"])
    salida = capsys.readouterr().out
    assert codigo == 1 and "FALLA  el alumno ve su propio comprobante" in salida


def test_el_png_de_prueba_es_una_imagen_de_verdad():
    imagen = Image.open(io.BytesIO(recorrido.png_diminuto(24, 16)))
    imagen.verify()
    assert imagen.format == "PNG" and imagen.size == (24, 16)


def test_el_navegador_guarda_y_manda_las_cookies_por_separado():
    uno, otro = recorrido.Navegador("http://127.0.0.1:1"), recorrido.Navegador("http://127.0.0.1:1")
    uno.cookies["sessionid"] = "abc"
    assert "sessionid=abc" in uno._cabeceras()["Cookie"] and "Cookie" not in otro._cabeceras()


def test_como_si_llegara_por_https_manda_las_cabeceras_que_pide_el_sitio():
    c = recorrido.Navegador("http://127.0.0.1:8080", host="lms.example.com", https=True)._cabeceras()
    assert c["Host"] == "lms.example.com" and c["X-Forwarded-Proto"] == "https" and c["Origin"] == "https://lms.example.com"
