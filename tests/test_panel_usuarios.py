"""El panel del dueño: su encabezado según el rol, y la lista de usuarios con sus roles y acciones."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test.utils import CaptureQueriesContext

from cursos.models import Curso
from cursos.roles import GRUPO_INSTRUCTOR
from paginas.models import AjustesSitio

pytestmark = [pytest.mark.django_db, pytest.mark.panel]

Usuario = get_user_model()
LISTA = "/admin/cuentas/usuario/"


def usuario(nombre, **campos):
    return Usuario.objects.create_user(username=nombre, password="clave-de-prueba-123", **campos)


def aplicar(admin_client, accion, *usuarios):
    return admin_client.post(LISTA, {"action": accion, "_selected_action": [u.pk for u in usuarios]}, follow=True)


# --- el encabezado ---


def test_el_encabezado_del_dueño_dice_panel_del_dueño(admin_client):
    assert "Cursosia · panel del dueño" in admin_client.get("/admin/").content.decode()


def test_el_encabezado_de_un_instructor_dice_panel_del_instructor(client):
    ana = usuario("ana", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    client.force_login(ana)
    html = client.get("/admin/").content.decode()
    assert "panel del instructor" in html
    assert "panel del dueño" not in html


def test_la_página_de_entrada_del_panel_no_dice_dueño_ni_instructor(client):
    html = client.get("/admin/login/").content.decode()
    assert "Cursosia · panel" in html
    assert "panel del dueño" not in html and "panel del instructor" not in html


def test_el_encabezado_usa_el_nombre_del_sitio_de_los_ajustes(admin_client):
    ajustes = AjustesSitio.cargar()
    ajustes.nombre_sitio = "Academia Andina"
    ajustes.save()
    html = admin_client.get("/admin/").content.decode()
    assert "Academia Andina · panel del dueño" in html
    assert "Panel de Academia Andina" in html


# --- la lista de usuarios ---


def test_la_lista_muestra_el_rol_de_cada_usuario(admin_client):
    usuario("beto", is_staff=True).groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    usuario("carla")
    html = admin_client.get(LISTA).content.decode()
    assert "Dueño" in html and "Instructor" in html and "Alumno" in html


def test_la_lista_no_hace_una_consulta_por_cada_usuario(admin_client):
    for numero in range(15):
        usuario(f"usuario{numero}").groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    with CaptureQueriesContext(connection) as consultas:
        admin_client.get(LISTA)
    assert len(consultas) < 20


# --- las acciones ---


def test_hacer_instructor_lo_mete_al_equipo_y_al_grupo(admin_client):
    carla = usuario("carla")
    aplicar(admin_client, "hacer_instructor", carla)
    carla.refresh_from_db()
    assert carla.is_staff is True
    assert carla.groups.filter(name=GRUPO_INSTRUCTOR).exists()


def test_quien_fue_hecho_instructor_entra_al_panel_y_solo_ve_sus_cursos(admin_client, client):
    carla = usuario("carla")
    Curso.objects.create(titulo="Curso ajeno", slug="ajeno", resumen="r")
    aplicar(admin_client, "hacer_instructor", carla)
    client.force_login(carla)
    assert client.get("/admin/").status_code == 200
    assert "Curso ajeno" not in client.get("/admin/cursos/curso/").content.decode()


def test_hacer_instructor_no_le_cambia_nada_al_dueño(admin_client):
    dueño = Usuario.objects.get(is_superuser=True)
    aplicar(admin_client, "hacer_instructor", dueño)
    assert not dueño.groups.filter(name=GRUPO_INSTRUCTOR).exists()


def test_quitar_el_rol_lo_saca_del_grupo_y_del_equipo(admin_client):
    ana = usuario("ana", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    aplicar(admin_client, "quitar_rol_de_instructor", ana)
    ana.refresh_from_db()
    assert not ana.groups.exists()
    assert ana.is_staff is False


def test_quitar_el_rol_no_saca_del_equipo_a_quien_tiene_otro_grupo(admin_client):
    ana = usuario("ana", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR), Group.objects.create(name="Editores"))
    aplicar(admin_client, "quitar_rol_de_instructor", ana)
    ana.refresh_from_db()
    assert ana.groups.filter(name="Editores").exists()
    assert ana.is_staff is True


def test_quitar_el_rol_no_saca_del_equipo_a_quien_tiene_un_permiso_propio(admin_client):
    ana = usuario("ana", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    ana.user_permissions.add(Permission.objects.get(codename="change_ajustessitio"))
    aplicar(admin_client, "quitar_rol_de_instructor", ana)
    ana.refresh_from_db()
    assert ana.is_staff is True


def test_los_cursos_de_quien_deja_de_ser_instructor_se_conservan(admin_client):
    ana = usuario("ana", is_staff=True)
    ana.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    curso = Curso.objects.create(titulo="De Ana", slug="de-ana", resumen="r", instructor=ana)
    aplicar(admin_client, "quitar_rol_de_instructor", ana)
    curso.refresh_from_db()
    assert curso.instructor == ana
