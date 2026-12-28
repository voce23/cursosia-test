import pytest
from django.core.management import call_command

from cursos.models import Curso, Leccion, Modulo
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db


def publicar(titulo, slug, **datos):
    return Curso.objects.create(titulo=titulo, slug=slug, resumen=f"Resumen de {titulo}", publicado=True, **datos)


# ---------- el catálogo ----------

def test_sin_cursos_publicados_el_catalogo_lo_dice(client):
    respuesta = client.get("/cursos/")
    assert respuesta.status_code == 200
    assert "Todavía no hay cursos publicados" in respuesta.content.decode()


def test_el_catalogo_muestra_los_publicados_y_oculta_los_borradores(client, curso):
    publicar("Curso visible", "curso-visible")
    html = client.get("/cursos/").content.decode()
    assert "Curso visible" in html
    assert curso.titulo not in html  # el fixture `curso` es un borrador


def test_el_catalogo_ordena_por_titulo(client):
    publicar("Zorro", "zorro")
    publicar("Abeja", "abeja")
    html = client.get("/cursos/").content.decode()
    assert html.index("Abeja") < html.index("Zorro")


def test_el_catalogo_dice_si_es_gratis_o_cuanto_cuesta(client):
    publicar("Gratis para todos", "gratis")
    publicar("De pago", "de-pago", precio="49.90")
    html = client.get("/cursos/").content.decode()
    assert html.count(">Gratis<") == 1
    assert "Precio: 49,90" in html


def test_el_catalogo_cuenta_los_modulos_con_su_plural(client, curso_publicado):
    publicar("Sin modulos", "sin-modulos")
    html = client.get("/cursos/").content.decode()
    assert "2 módulos" in html
    assert "0 módulos" in html
    Modulo.objects.filter(curso=curso_publicado).exclude(orden=1).delete()
    assert "1 módulo<" in client.get("/cursos/").content.decode()


def test_cada_curso_del_catalogo_enlaza_a_su_pagina(client):
    publicar("Con enlace", "con-enlace")
    assert 'href="/cursos/con-enlace/"' in client.get("/cursos/").content.decode()


def test_el_menu_y_el_inicio_llevan_al_catalogo(client):
    inicio = client.get("/").content.decode()
    assert inicio.count('href="/cursos/"') == 2  # el menú y el botón «Ver los cursos»


def test_el_catalogo_hace_pocas_consultas_aunque_haya_muchos_cursos(client, django_assert_num_queries):
    AjustesSitio.cargar()  # la fila de ajustes se crea la primera vez: aquí ya existe
    for n in range(5):
        publicar(f"Curso {n}", f"curso-{n}")
    with django_assert_num_queries(4):  # los ajustes, el menú, el pie y la lista de cursos
        client.get("/cursos/")


def test_el_texto_de_un_curso_no_se_ejecuta_como_html(client):
    publicar("<script>alert(1)</script>", "trampa")
    html = client.get("/cursos/").content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


# ---------- la página de un curso ----------

def test_la_pagina_del_curso_muestra_sus_modulos_y_lecciones_en_orden(client, curso_publicado):
    html = client.get("/cursos/python-desde-cero/").content.decode()
    assert "Python desde cero" in html
    assert html.index("1. Primeros pasos") < html.index("2. Tu primera página")
    assert html.index("Primeros pasos: lección 1") < html.index("Primeros pasos: lección 2")


def test_la_pagina_del_curso_muestra_los_minutos_solo_si_los_hay(client, curso_publicado):
    leccion = Leccion.objects.filter(modulo__curso=curso_publicado).first()
    leccion.minutos = 12
    leccion.save()
    html = client.get("/cursos/python-desde-cero/").content.decode()
    assert html.count("min</span>") == 1
    assert "· 12 min" in html


def test_un_borrador_da_404_en_su_pagina(client, curso):
    assert client.get("/cursos/python-desde-cero/").status_code == 404


def test_ni_el_dueno_ve_un_borrador_en_el_sitio(admin_client, curso):
    assert admin_client.get("/cursos/python-desde-cero/").status_code == 404  # para revisarlo existe el panel


def test_una_direccion_que_no_existe_da_404(client):
    assert client.get("/cursos/no-existe/").status_code == 404


def test_un_curso_sin_modulos_lo_dice(client):
    publicar("Vacio", "vacio")
    assert "todavía no tiene módulos" in client.get("/cursos/vacio/").content.decode()


def test_la_pagina_del_curso_hace_las_mismas_consultas_con_pocas_o_muchas_lecciones(client, django_assert_num_queries, curso_publicado):
    AjustesSitio.cargar()
    for numero in range(3, 9):
        Leccion.objects.create(modulo=Modulo.objects.filter(curso=curso_publicado).first(), titulo=f"Extra {numero}", orden=numero)
    with django_assert_num_queries(6):  # el curso, sus módulos, sus lecciones, y los ajustes, el menú y el pie
        assert client.get("/cursos/python-desde-cero/").status_code == 200


def test_get_absolute_url_lleva_a_la_pagina_del_curso(curso):
    assert curso.get_absolute_url() == "/cursos/python-desde-cero/"


@pytest.mark.panel
def test_el_panel_ofrece_ver_el_curso_en_el_sitio(admin_client, curso_publicado):
    html = admin_client.get(f"/admin/cursos/curso/{curso_publicado.pk}/change/").content.decode()
    assert "Ver en el sitio" in html


# ---------- con el curso de prueba ----------

def test_con_el_curso_de_prueba_solo_se_ve_el_publicado(client):
    call_command("loaddata", "curso_demo", verbosity=0)
    html = client.get("/cursos/").content.decode()
    assert "Curso de prueba: tu primer sitio con Django" in html
    assert "Curso de pago (borrador)" not in html
    assert client.get("/cursos/curso-de-pago-borrador/").status_code == 404
    assert client.get("/cursos/curso-de-prueba/").status_code == 200
