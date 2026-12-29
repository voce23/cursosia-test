import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission

from paginas.models import AjustesSitio

pytestmark = [pytest.mark.django_db, pytest.mark.panel]

FICHA = "/admin/paginas/ajustessitio/1/change/"
COLORES = {"color_marca": "#2a62ee", "color_fondo": "#f6f7fb", "moneda": "Bs"}  # el selector de color del navegador siempre los manda


def test_sin_iniciar_sesion_el_panel_manda_al_acceso(client):
    respuesta = client.get("/admin/")
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/admin/login/")


def test_el_dueno_ve_el_panel_con_los_titulos_en_espanol(admin_client):
    html = admin_client.get("/admin/").content.decode()
    assert "Cursosia · panel del dueño" in html
    assert "Qué quieres administrar" in html
    assert "Páginas del sitio" in html
    assert "Ajustes del sitio" in html
    assert "Cuentas y usuarios" in html
    assert "Usuarios" in html


def test_la_lista_de_ajustes_lleva_directo_a_la_ficha(admin_client):
    respuesta = admin_client.get("/admin/paginas/ajustessitio/")
    assert respuesta.status_code == 302
    assert respuesta["Location"] == FICHA
    assert AjustesSitio.objects.count() == 1


def test_la_ficha_se_muestra_en_dos_grupos_y_con_el_boton_ver_en_el_sitio(admin_client):
    AjustesSitio.cargar()
    html = admin_client.get(FICHA).content.decode()
    assert "Textos principales" in html
    assert "Página de inicio" in html
    assert "Ver en el sitio" in html


def test_un_cambio_hecho_en_el_panel_se_ve_en_el_sitio(admin_client, client):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Academia Andina", "lema": "Aprende a tu ritmo", "texto_inicio": "Pronto abrimos las inscripciones.", **COLORES}
    respuesta = admin_client.post(FICHA, datos)
    assert respuesta.status_code == 302
    html = client.get("/").content.decode()
    assert "Academia Andina" in html
    assert "Aprende a tu ritmo" in html
    assert "Pronto abrimos las inscripciones." in html
    assert AjustesSitio.objects.count() == 1


def test_el_aviso_al_guardar_esta_bien_escrito_en_espanol(admin_client):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Academia Andina", "lema": "Aprende a tu ritmo", "texto_inicio": "Hola", **COLORES}
    html = admin_client.post(FICHA, datos, follow=True).content.decode()
    assert "El ajuste del sitio" in html
    assert "se cambió correctamente" in html


def test_los_ajustes_no_se_agregan_ni_se_borran(admin_client):
    AjustesSitio.cargar()
    assert admin_client.get("/admin/paginas/ajustessitio/add/").status_code == 403
    assert admin_client.get(FICHA.replace("change/", "delete/")).status_code == 403


def test_el_panel_lista_a_los_usuarios(admin_client):
    get_user_model().objects.create_user(username="ana", password="clave-de-prueba-123")
    html = admin_client.get("/admin/cuentas/usuario/").content.decode()
    assert "ana" in html


def test_un_miembro_del_equipo_sin_permisos_no_ve_los_ajustes(client):
    editora = get_user_model().objects.create_user(username="editora", password="clave-de-prueba-123", is_staff=True)
    client.force_login(editora)
    assert client.get("/admin/").status_code == 200
    assert "Ajustes del sitio" not in client.get("/admin/").content.decode()
    AjustesSitio.cargar()
    assert client.get(FICHA).status_code == 403


def test_un_grupo_con_el_permiso_de_cambiar_ajustes_deja_editar_a_quien_pertenece(client):
    editores = Group.objects.create(name="Editores")
    editores.permissions.add(Permission.objects.get(codename="change_ajustessitio"))
    editora = get_user_model().objects.create_user(username="editora", password="clave-de-prueba-123", is_staff=True)
    editora.groups.add(editores)
    client.force_login(editora)
    AjustesSitio.cargar()
    assert client.get(FICHA).status_code == 200
    assert "Ajustes del sitio" in client.get("/admin/").content.decode()
    assert client.get("/admin/cuentas/usuario/").status_code == 403
    assert client.get("/admin/auth/group/").status_code == 403


def test_un_usuario_normal_sin_ser_del_equipo_no_entra_al_panel(client):
    ana = get_user_model().objects.create_user(username="ana", password="clave-de-prueba-123")
    client.force_login(ana)
    respuesta = client.get("/admin/")
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith("/admin/login/")
