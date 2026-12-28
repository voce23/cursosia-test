"""Los roles del panel: el dueño lo ve todo; un instructor solo ve y edita sus cursos."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from cursos.models import Curso, Modulo
from cursos.roles import GRUPO_INSTRUCTOR

pytestmark = [pytest.mark.panel, pytest.mark.django_db]

Usuario = get_user_model()


def nuevo_instructor(nombre):
    usuario = Usuario.objects.create_user(username=nombre, password="clave-de-prueba-123", is_staff=True)
    usuario.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    return usuario


@pytest.fixture
def django_apps_vacias():
    """Un registro de apps sin ninguna app: así se ve el estado de migración antes de migrar `auth`."""
    from django.apps.registry import Apps

    return Apps()


@pytest.fixture
def ana(db):
    return nuevo_instructor("ana")


@pytest.fixture
def beto(db):
    return nuevo_instructor("beto")


@pytest.fixture
def curso_de_ana(ana):
    curso = Curso.objects.create(titulo="Curso de Ana", slug="curso-de-ana", resumen="r", instructor=ana)
    Modulo.objects.create(curso=curso, titulo="Módulo de Ana", orden=1)
    return curso


@pytest.fixture
def curso_de_beto(beto):
    curso = Curso.objects.create(titulo="Curso de Beto", slug="curso-de-beto", resumen="r", instructor=beto)
    Modulo.objects.create(curso=curso, titulo="Módulo de Beto", orden=1)
    return curso


@pytest.fixture
def como_ana(client, ana):
    client.force_login(ana)
    return client


def datos_del_curso(curso, **cambios):
    """Lo que manda el formulario del panel al guardar un curso (con la lista de módulos vacía)."""
    datos = {"titulo": curso.titulo, "slug": curso.slug, "resumen": curso.resumen, "descripcion": "",
             "modulos-TOTAL_FORMS": 0, "modulos-INITIAL_FORMS": 0, "modulos-MIN_NUM_FORMS": 0, "modulos-MAX_NUM_FORMS": 1000}
    datos.update(cambios)
    return datos


# --- el grupo ---


def test_el_grupo_instructor_existe_despues_de_migrar():
    assert Group.objects.filter(name=GRUPO_INSTRUCTOR).exists()


def test_un_migrate_parcial_sin_las_tablas_de_auth_no_falla_ni_crea_el_grupo(django_apps_vacias):
    from cursos.apps import CursosConfig
    from cursos.roles import crear_grupo_instructor

    Group.objects.filter(name=GRUPO_INSTRUCTOR).delete()
    crear_grupo_instructor(sender=CursosConfig, apps=django_apps_vacias)
    assert not Group.objects.filter(name=GRUPO_INSTRUCTOR).exists()


def test_despues_de_un_migrate_completo_el_grupo_se_vuelve_a_crear():
    from django.apps import apps
    from cursos.roles import crear_grupo_instructor

    Group.objects.filter(name=GRUPO_INSTRUCTOR).delete()
    crear_grupo_instructor(sender=apps.get_app_config("cursos"))
    assert Group.objects.get(name=GRUPO_INSTRUCTOR).permissions.count() == 11


def test_si_el_dueño_le_quita_un_permiso_al_grupo_otro_migrate_no_se_lo_devuelve():
    from django.apps import apps
    from cursos.roles import crear_grupo_instructor

    grupo = Group.objects.get(name=GRUPO_INSTRUCTOR)
    grupo.permissions.remove(grupo.permissions.get(codename="add_curso"))
    crear_grupo_instructor(sender=apps.get_app_config("cursos"))
    assert not grupo.permissions.filter(codename="add_curso").exists()


def test_el_grupo_instructor_edita_contenido_pero_no_borra_cursos_ni_toca_usuarios_ni_ajustes():
    codigos = set(Group.objects.get(name=GRUPO_INSTRUCTOR).permissions.values_list("codename", flat=True))
    assert {"view_curso", "add_curso", "change_curso", "add_modulo", "change_leccion", "delete_leccion"} <= codigos
    assert not codigos & {"delete_curso", "add_usuario", "change_usuario", "change_ajustessitio", "view_mensajecontacto"}


# --- lo que ve un instructor ---


def test_un_instructor_ve_en_la_lista_solo_sus_cursos(como_ana, curso_de_ana, curso_de_beto):
    html = como_ana.get("/admin/cursos/curso/").content.decode()
    assert "Curso de Ana" in html
    assert "Curso de Beto" not in html


def test_un_instructor_ve_en_la_lista_solo_sus_modulos(como_ana, curso_de_ana, curso_de_beto):
    html = como_ana.get("/admin/cursos/modulo/").content.decode()
    assert "Módulo de Ana" in html
    assert "Módulo de Beto" not in html


def test_la_lista_de_cursos_de_un_instructor_no_filtra_los_titulos_de_cursos_ajenos(como_ana, curso_de_ana, curso_de_beto):
    assert "Curso de Beto" not in como_ana.get("/admin/cursos/modulo/").content.decode()


def test_un_instructor_abre_su_propio_curso(como_ana, curso_de_ana):
    assert como_ana.get(f"/admin/cursos/curso/{curso_de_ana.pk}/change/").status_code == 200


def test_un_instructor_no_abre_el_curso_de_otro(como_ana, curso_de_beto):
    respuesta = como_ana.get(f"/admin/cursos/curso/{curso_de_beto.pk}/change/")
    assert respuesta.status_code != 200
    assert "Curso de Beto" not in respuesta.content.decode()


def test_un_instructor_no_abre_el_módulo_de_otro(como_ana, curso_de_beto):
    modulo = curso_de_beto.modulos.get()
    assert como_ana.get(f"/admin/cursos/modulo/{modulo.pk}/change/").status_code != 200


def test_un_instructor_no_puede_cambiar_el_curso_de_otro_aunque_mande_el_formulario(como_ana, curso_de_beto):
    respuesta = como_ana.post(f"/admin/cursos/curso/{curso_de_beto.pk}/change/", datos_del_curso(curso_de_beto, titulo="Secuestrado"))
    assert respuesta.status_code != 200
    curso_de_beto.refresh_from_db()
    assert curso_de_beto.titulo == "Curso de Beto"


def test_un_instructor_no_puede_cambiar_el_módulo_de_otro_aunque_mande_el_formulario(como_ana, curso_de_beto):
    modulo = curso_de_beto.modulos.get()
    datos = {"curso": curso_de_beto.pk, "titulo": "Secuestrado", "orden": 1, "lecciones-TOTAL_FORMS": 0,
             "lecciones-INITIAL_FORMS": 0, "lecciones-MIN_NUM_FORMS": 0, "lecciones-MAX_NUM_FORMS": 1000}
    assert como_ana.post(f"/admin/cursos/modulo/{modulo.pk}/change/", datos).status_code != 200
    modulo.refresh_from_db()
    assert modulo.titulo == "Módulo de Beto"


def test_un_instructor_no_puede_borrar_el_curso_de_otro(como_ana, curso_de_beto):
    como_ana.post(f"/admin/cursos/curso/{curso_de_beto.pk}/delete/", {"post": "yes"})
    assert Curso.objects.filter(pk=curso_de_beto.pk).exists()


def test_un_instructor_no_puede_borrar_ni_su_propio_curso(como_ana, curso_de_ana):
    assert como_ana.get(f"/admin/cursos/curso/{curso_de_ana.pk}/delete/").status_code == 403
    como_ana.post(f"/admin/cursos/curso/{curso_de_ana.pk}/delete/", {"post": "yes"})
    assert Curso.objects.filter(pk=curso_de_ana.pk).exists()


# --- lo que puede hacer en lo suyo ---


def test_un_instructor_cambia_el_texto_de_su_curso(como_ana, curso_de_ana):
    como_ana.post(f"/admin/cursos/curso/{curso_de_ana.pk}/change/", datos_del_curso(curso_de_ana, titulo="Curso de Ana, versión 2"))
    curso_de_ana.refresh_from_db()
    assert curso_de_ana.titulo == "Curso de Ana, versión 2"


def test_un_instructor_no_puede_publicar_su_curso_aunque_lo_mande_en_el_formulario(como_ana, curso_de_ana):
    como_ana.post(f"/admin/cursos/curso/{curso_de_ana.pk}/change/", datos_del_curso(curso_de_ana, publicado="on"))
    curso_de_ana.refresh_from_db()
    assert curso_de_ana.publicado is False


def test_un_instructor_no_puede_cambiar_el_precio_de_su_curso_aunque_lo_mande_en_el_formulario(como_ana, curso_de_ana):
    como_ana.post(f"/admin/cursos/curso/{curso_de_ana.pk}/change/", datos_del_curso(curso_de_ana, precio="99"))
    curso_de_ana.refresh_from_db()
    assert curso_de_ana.precio == 0


def test_un_instructor_no_puede_pasarle_su_curso_a_otro_instructor(como_ana, curso_de_ana, beto):
    como_ana.post(f"/admin/cursos/curso/{curso_de_ana.pk}/change/", datos_del_curso(curso_de_ana, instructor=beto.pk))
    curso_de_ana.refresh_from_db()
    assert curso_de_ana.instructor.username == "ana"


def test_el_curso_que_crea_un_instructor_queda_a_su_nombre_y_como_borrador(como_ana, ana):
    como_ana.post("/admin/cursos/curso/add/", datos_del_curso(Curso(titulo="Nuevo", slug="nuevo", resumen="r")))
    curso = Curso.objects.get(slug="nuevo")
    assert curso.instructor == ana
    assert curso.publicado is False


def test_al_crear_un_módulo_un_instructor_solo_puede_elegir_sus_propios_cursos(como_ana, curso_de_ana, curso_de_beto):
    html = como_ana.get("/admin/cursos/modulo/add/").content.decode()
    assert "Curso de Ana" in html
    assert "Curso de Beto" not in html


def test_un_instructor_no_puede_crear_un_módulo_en_el_curso_de_otro(como_ana, curso_de_ana, curso_de_beto):
    datos = {"curso": curso_de_beto.pk, "titulo": "Colado", "orden": 1, "lecciones-TOTAL_FORMS": 0,
             "lecciones-INITIAL_FORMS": 0, "lecciones-MIN_NUM_FORMS": 0, "lecciones-MAX_NUM_FORMS": 1000}
    como_ana.post("/admin/cursos/modulo/add/", datos)
    assert not Modulo.objects.filter(titulo="Colado").exists()


# --- lo que no ve un instructor ---


def test_un_instructor_no_entra_a_usuarios_ni_a_ajustes_ni_a_mensajes(como_ana):
    for direccion in ("/admin/cuentas/usuario/", "/admin/paginas/ajustessitio/", "/admin/paginas/mensajecontacto/", "/admin/auth/group/"):
        assert como_ana.get(direccion).status_code == 403, direccion


def test_el_inicio_del_panel_de_un_instructor_solo_muestra_cursos(como_ana):
    html = como_ana.get("/admin/").content.decode()
    assert "/admin/cursos/curso/" in html
    assert "/admin/cuentas/usuario/" not in html
    assert "/admin/paginas/" not in html


# --- el dueño ---


def test_el_dueño_ve_los_cursos_de_todos(admin_client, curso_de_ana, curso_de_beto):
    html = admin_client.get("/admin/cursos/curso/").content.decode()
    assert "Curso de Ana" in html and "Curso de Beto" in html


def test_el_dueño_puede_publicar_poner_precio_y_asignar_instructor(admin_client, curso_de_ana, beto):
    admin_client.post(f"/admin/cursos/curso/{curso_de_ana.pk}/change/", datos_del_curso(curso_de_ana, publicado="on", precio="25", instructor=beto.pk))
    curso_de_ana.refresh_from_db()
    assert curso_de_ana.publicado is True
    assert curso_de_ana.precio == 25
    assert curso_de_ana.instructor == beto


def test_el_dueño_puede_borrar_un_curso(admin_client, curso_de_ana):
    admin_client.post(f"/admin/cursos/curso/{curso_de_ana.pk}/delete/", {"post": "yes"})
    assert not Curso.objects.filter(pk=curso_de_ana.pk).exists()
