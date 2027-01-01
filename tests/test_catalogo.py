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
    assert html.count('class="etiqueta gratis">Gratis<') == 1  # el enlace «Gratis» del filtro tiene la misma palabra: se cuenta solo la etiqueta de la tarjeta
    assert "<strong>49,90 Bs</strong>" in html


def test_el_catalogo_cuenta_las_lecciones_sin_repetir_ninguna_y_con_su_plural(client, curso_publicado):
    publicar("Sin modulos", "sin-modulos")
    html = client.get("/cursos/").content.decode()
    assert "<span>4 lecciones</span>" in html  # 2 módulos × 2 lecciones: al unir las tablas una lección no se cuenta dos veces
    assert "<span>Próximamente</span>" in html  # el curso sin lecciones no dice «0 lecciones»
    Leccion.objects.filter(modulo__curso=curso_publicado).exclude(pk=Leccion.objects.filter(modulo__curso=curso_publicado).first().pk).delete()
    assert "<span>1 lección</span>" in client.get("/cursos/").content.decode()


def test_el_catalogo_suma_los_minutos_de_las_lecciones_una_sola_vez(client, curso_publicado):
    for leccion, minutos in zip(Leccion.objects.filter(modulo__curso=curso_publicado).order_by("pk"), (10, 20, 30, 5)):
        Leccion.objects.filter(pk=leccion.pk).update(minutos=minutos)
    assert "<span>1 h 5 min</span>" in client.get("/cursos/").content.decode()  # 10 + 20 + 30 + 5 = 65 minutos, no el doble por los módulos


def test_un_curso_sin_minutos_no_dice_cero_minutos(client, curso_publicado):
    html = client.get("/cursos/").content.decode()
    assert "0 min" not in html and "<span>4 lecciones</span>" in html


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
    assert html.count('class="minutos"') == 1  # solo la lección que tiene minutos los muestra; las otras tres no dicen «0 min»
    assert '<span class="minutos">· 12 min</span>' in html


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


def test_el_filtro_gratis_muestra_solo_los_gratis_y_el_de_pago_solo_los_de_pago(client):
    publicar("Curso libre", "libre")
    publicar("Curso caro", "caro", precio="49.90")
    gratis = client.get("/cursos/?precio=gratis").content.decode()
    pago = client.get("/cursos/?precio=pago").content.decode()
    todos = client.get("/cursos/").content.decode()
    assert "Curso libre" in gratis and "Curso caro" not in gratis
    assert "Curso caro" in pago and "Curso libre" not in pago  # «De pago» no deja pasar al curso que cuesta 0
    assert "Curso libre" in todos and "Curso caro" in todos
    assert "No hay cursos" not in gratis + pago + todos


def test_un_filtro_sin_cursos_lo_dice_y_ofrece_ver_todos(client):
    publicar("Curso libre", "libre")
    html = client.get("/cursos/?precio=pago").content.decode()
    assert "No hay cursos de pago por ahora" in html and 'href="/cursos/"' in html


def test_la_tarjeta_nombra_al_instructor_solo_si_tiene_nombre_y_nunca_muestra_su_usuario(client, django_user_model):
    sin_nombre = django_user_model.objects.create_user(username="usuario-privado-77", password="x")
    con_nombre = django_user_model.objects.create_user(username="otro-usuario-88", password="x", first_name="Ana", last_name="Pérez")
    publicar("Curso A", "curso-a", instructor=sin_nombre)
    publicar("Curso B", "curso-b", instructor=con_nombre)
    html = client.get("/cursos/").content.decode()
    assert "Por Ana Pérez" in html
    assert "usuario-privado-77" not in html and "otro-usuario-88" not in html  # el nombre de usuario es privado
    assert html.count("Por ") == 1  # el curso cuyo instructor no tiene nombre completo no dice «Por »
