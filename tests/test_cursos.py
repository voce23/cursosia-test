from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction

from cursos.models import Curso, Leccion, Modulo

pytestmark = pytest.mark.django_db


# ---------- modelos ----------

def test_un_curso_nuevo_es_un_borrador_gratis(curso):
    assert curso.publicado is False
    assert curso.precio == 0
    assert curso.es_gratis is True


@pytest.mark.parametrize("precio, gratis", [
    pytest.param("0", True, id="cero"),
    pytest.param("0.00", True, id="cero-con-decimales"),
    pytest.param("0.01", False, id="un-centavo"),
    pytest.param("49.90", False, id="con-precio"),
])
def test_un_curso_es_gratis_solo_si_su_precio_es_cero(curso, precio, gratis):
    curso.precio = Decimal(precio)
    assert curso.es_gratis is gratis


@pytest.mark.parametrize("precio", ["-0.01", "-1", "-49.90"])
def test_un_precio_negativo_no_pasa_la_validacion(curso, precio):
    curso.precio = Decimal(precio)
    with pytest.raises(ValidationError) as error:
        curso.full_clean()
    assert "precio" in error.value.message_dict


def test_la_direccion_corta_no_se_repite(curso):
    with pytest.raises(IntegrityError), transaction.atomic():
        Curso.objects.create(titulo="Otro", slug="python-desde-cero", resumen="x")


def test_los_nombres_en_texto_se_leen_bien(curso, modulo, leccion):
    assert str(curso) == "Python desde cero"
    assert str(modulo) == "Python desde cero: Primeros pasos"
    assert str(leccion) == "Bienvenida"


def test_los_modulos_y_las_lecciones_salen_en_su_orden(curso):
    segundo = Modulo.objects.create(curso=curso, titulo="Segundo", orden=2)
    primero = Modulo.objects.create(curso=curso, titulo="Primero", orden=1)
    Leccion.objects.create(modulo=primero, titulo="B", orden=2)
    Leccion.objects.create(modulo=primero, titulo="A", orden=1)
    assert list(curso.modulos.all()) == [primero, segundo]
    assert [le.titulo for le in primero.lecciones.all()] == ["A", "B"]


def test_las_lecciones_se_alcanzan_desde_el_modulo_y_el_curso_desde_la_leccion(curso, modulo, leccion):
    assert modulo.lecciones.get() == leccion
    assert leccion.modulo.curso == curso


def test_un_curso_con_modulos_trae_todo_su_contenido_en_orden(curso_con_modulos):
    modulos = list(curso_con_modulos.modulos.all())
    assert [m.titulo for m in modulos] == ["Primeros pasos", "Tu primera página"]
    assert [m.lecciones.count() for m in modulos] == [2, 2]


def test_borrar_un_curso_borra_sus_modulos_y_lecciones(curso, leccion):
    curso.delete()
    assert Modulo.objects.count() == 0
    assert Leccion.objects.count() == 0


def test_borrar_un_modulo_no_borra_el_curso(curso, modulo):
    modulo.delete()
    assert Curso.objects.filter(pk=curso.pk).exists()


def test_el_enlace_del_video_debe_ser_un_enlace(modulo):
    leccion = Leccion(modulo=modulo, titulo="Bienvenida", url_video="no es un enlace")
    with pytest.raises(ValidationError) as error:
        leccion.full_clean()
    assert "url_video" in error.value.message_dict


# ---------- curso de prueba (fixture) ----------

def test_el_curso_de_prueba_se_carga_completo():
    call_command("loaddata", "curso_demo", verbosity=0)
    assert (Curso.objects.count(), Modulo.objects.count(), Leccion.objects.count()) == (2, 3, 6)
    demo = Curso.objects.get(slug="curso-de-prueba")
    assert demo.publicado and demo.es_gratis
    assert [m.titulo for m in demo.modulos.all()] == ["Primeros pasos", "Tu primera página"]
    assert Leccion.objects.filter(modulo__curso=demo).count() == 5


def test_cargar_el_curso_de_prueba_dos_veces_no_duplica():
    call_command("loaddata", "curso_demo", verbosity=0)
    call_command("loaddata", "curso_demo", verbosity=0)
    assert (Curso.objects.count(), Modulo.objects.count(), Leccion.objects.count()) == (2, 3, 6)


def test_el_curso_de_prueba_incluye_un_borrador_de_pago():
    call_command("loaddata", "curso_demo", verbosity=0)
    borrador = Curso.objects.get(slug="curso-de-pago-borrador")
    assert not borrador.publicado
    assert not borrador.es_gratis


# ---------- panel ----------

@pytest.mark.panel
def test_el_panel_muestra_la_seccion_cursos(admin_client):
    html = admin_client.get("/admin/").content.decode()
    assert "Cursos" in html
    assert "Módulos" in html


@pytest.mark.panel
def test_la_lista_de_cursos_muestra_titulo_precio_y_estado(admin_client, curso):
    html = admin_client.get("/admin/cursos/curso/").content.decode()
    assert "Python desde cero" in html
    assert "Publicado" in html


@pytest.mark.panel
def test_la_lista_de_cursos_se_filtra_por_publicado(admin_client, curso):
    Curso.objects.create(titulo="Ya publicado", slug="ya-publicado", resumen="x", publicado=True)
    html = admin_client.get("/admin/cursos/curso/?publicado__exact=1").content.decode()
    assert "Ya publicado" in html
    assert "Python desde cero" not in html


@pytest.mark.panel
def test_la_ficha_del_curso_trae_sus_modulos_y_la_direccion_automatica(admin_client, curso, modulo):
    html = admin_client.get(f"/admin/cursos/curso/{curso.pk}/change/").content.decode()
    assert "Primeros pasos" in html
    assert "data-prepopulated-fields" in html
    assert "id_slug" in html


@pytest.mark.panel
def test_la_ficha_del_modulo_trae_sus_lecciones(admin_client, modulo):
    Leccion.objects.create(modulo=modulo, titulo="Bienvenida")
    html = admin_client.get(f"/admin/cursos/modulo/{modulo.pk}/change/").content.decode()
    assert "Bienvenida" in html


@pytest.mark.panel
def test_el_dueno_crea_un_curso_con_un_modulo_desde_el_panel(admin_client):
    datos = {
        "titulo": "Curso nuevo", "slug": "curso-nuevo", "resumen": "Resumen", "descripcion": "",
        "precio": "0", "publicado": "on",
        "modulos-TOTAL_FORMS": "1", "modulos-INITIAL_FORMS": "0",
        "modulos-MIN_NUM_FORMS": "0", "modulos-MAX_NUM_FORMS": "1000",
        "modulos-0-titulo": "Primer módulo", "modulos-0-orden": "1",
    }
    respuesta = admin_client.post("/admin/cursos/curso/add/", datos)
    assert respuesta.status_code == 302
    curso = Curso.objects.get(slug="curso-nuevo")
    assert curso.publicado
    assert curso.modulos.get().titulo == "Primer módulo"


@pytest.mark.panel
def test_sin_iniciar_sesion_no_se_ve_el_panel_de_cursos(client):
    respuesta = client.get("/admin/cursos/curso/")
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/admin/login/")
