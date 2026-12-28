import pytest

from cursos.models import Curso, Inscripcion, Leccion
from paginas.models import AjustesSitio

ID = "jNQXAC9IVRw"
pytestmark = pytest.mark.django_db


# ---------- la lección en el modelo ----------

def test_get_absolute_url_lleva_a_la_pagina_de_la_leccion(leccion):
    assert leccion.get_absolute_url() == f"/cursos/python-desde-cero/leccion/{leccion.pk}/"


def test_video_id_sale_del_enlace_de_la_leccion(leccion):
    leccion.url_video = f"https://youtu.be/{ID}"
    assert leccion.video_id == ID
    leccion.url_video = ""
    assert leccion.video_id == ""


# ---------- la página de una lección ----------

def primera(curso):
    return Leccion.objects.filter(modulo__curso=curso).order_by("modulo__orden", "orden").first()


def pagina(client, leccion, curso="python-desde-cero"):
    return client.get(f"/cursos/{curso}/leccion/{leccion.pk}/")


def test_la_leccion_muestra_su_titulo_su_modulo_y_su_lugar(inscrito_en_sesion, curso_publicado):
    una = primera(curso_publicado)
    html = pagina(inscrito_en_sesion, una).content.decode()
    assert una.titulo in html
    assert "Primeros pasos" in html
    assert "Lección 1 de 4" in html


def test_con_enlace_de_youtube_se_incrusta_el_video_de_forma_segura(inscrito_en_sesion, curso_publicado):
    una = primera(curso_publicado)
    una.url_video = f"https://www.youtube.com/watch?v={ID}"
    una.save()
    html = pagina(inscrito_en_sesion, una).content.decode()
    assert f'src="https://www.youtube-nocookie.com/embed/{ID}"' in html
    assert 'title="Video de la lección:' in html
    assert 'loading="lazy"' in html
    assert 'referrerpolicy="strict-origin-when-cross-origin"' in html
    assert 'referrerpolicy="no-referrer"' not in html  # sin Referer, YouTube muestra un error


def test_un_enlace_de_otro_servicio_se_ofrece_como_enlace_y_no_se_incrusta(inscrito_en_sesion, curso_publicado):
    una = primera(curso_publicado)
    una.url_video = "https://vimeo.com/123456789"
    una.save()
    html = pagina(inscrito_en_sesion, una).content.decode()
    assert "<iframe" not in html
    assert 'href="https://vimeo.com/123456789"' in html
    assert 'rel="noopener noreferrer"' in html


def test_sin_enlace_la_leccion_lo_dice(inscrito_en_sesion, curso_publicado):
    html = pagina(inscrito_en_sesion, primera(curso_publicado)).content.decode()
    assert "Esta lección todavía no tiene video." in html
    assert "<iframe" not in html


def test_el_texto_de_la_leccion_se_muestra_en_parrafos(inscrito_en_sesion, curso_publicado):
    una = primera(curso_publicado)
    una.contenido = "Primer párrafo.\n\nSegundo párrafo."
    una.save()
    html = pagina(inscrito_en_sesion, una).content.decode()
    assert "<p>Primer párrafo.</p>" in html
    assert "<p>Segundo párrafo.</p>" in html


def test_el_texto_de_una_leccion_no_se_ejecuta_como_html(inscrito_en_sesion, curso_publicado):
    una = primera(curso_publicado)
    una.titulo = "<b>Titulo</b>"
    una.contenido = "<script>alert(1)</script>"
    una.url_video = "https://www.youtube.com/watch?v=<script>x</script>"
    una.save()
    html = pagina(inscrito_en_sesion, una).content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert "<b>Titulo</b>" not in html
    assert "<iframe" not in html  # un identificador con código no es un video: no se incrusta


def test_la_primera_leccion_no_tiene_anterior_y_la_ultima_no_tiene_siguiente(inscrito_en_sesion, curso_publicado):
    todas = list(Leccion.objects.filter(modulo__curso=curso_publicado).order_by("modulo__orden", "orden"))
    primera_html = pagina(inscrito_en_sesion, todas[0]).content.decode()
    ultima_html = pagina(inscrito_en_sesion, todas[-1]).content.decode()
    assert "←" not in primera_html.split('class="paso-a-paso"')[1]
    assert f'href="{todas[1].get_absolute_url()}"' in primera_html
    assert "→" not in ultima_html.split('class="paso-a-paso"')[1]
    assert f'href="{todas[-2].get_absolute_url()}"' in ultima_html


def test_el_siguiente_de_la_ultima_leccion_de_un_modulo_es_la_primera_del_siguiente(inscrito_en_sesion, curso_publicado):
    todas = list(Leccion.objects.filter(modulo__curso=curso_publicado).order_by("modulo__orden", "orden"))
    html = pagina(inscrito_en_sesion, todas[1]).content.decode()  # la última del módulo 1
    assert f'href="{todas[2].get_absolute_url()}"' in html
    assert todas[2].modulo != todas[1].modulo


def test_la_pagina_del_curso_enlaza_a_cada_leccion(inscrito_en_sesion, curso_publicado):
    html = inscrito_en_sesion.get("/cursos/python-desde-cero/").content.decode()
    for una in Leccion.objects.filter(modulo__curso=curso_publicado):
        assert f'href="{una.get_absolute_url()}"' in html


def test_la_leccion_de_un_curso_borrador_da_404(client, curso_con_modulos):
    una = primera(curso_con_modulos)  # curso_con_modulos es un borrador
    assert pagina(client, una).status_code == 404


def test_ni_el_dueno_ve_la_leccion_de_un_borrador_en_el_sitio(admin_client, curso_con_modulos):
    assert pagina(admin_client, primera(curso_con_modulos)).status_code == 404


def test_una_leccion_que_no_existe_da_404(inscrito_en_sesion, curso_publicado):
    assert inscrito_en_sesion.get("/cursos/python-desde-cero/leccion/999999/").status_code == 404


def test_una_leccion_con_la_direccion_de_otro_curso_da_404(inscrito_en_sesion, alumno, curso_publicado):
    una = primera(curso_publicado)
    otro = Curso.objects.create(titulo="Otro curso", slug="otro-curso", resumen="x", publicado=True)
    Inscripcion.objects.create(alumno=alumno, curso=otro)  # con acceso a ese curso, la lección ajena da 404 (sin acceso, antes lo mandan a inscribirse)
    assert inscrito_en_sesion.get(f"/cursos/{otro.slug}/leccion/{una.pk}/").status_code == 404


def test_la_pagina_de_una_leccion_hace_pocas_consultas(inscrito_en_sesion, django_assert_num_queries, curso_publicado):
    AjustesSitio.cargar()
    una = primera(curso_publicado)
    with django_assert_num_queries(9):  # los ajustes, el menú, el pie, la sesión, el usuario, el curso, la inscripción, todas sus lecciones y las que ya completó
        assert pagina(inscrito_en_sesion, una).status_code == 200


def test_la_pagina_del_curso_hace_6_consultas_con_los_enlaces_a_las_lecciones(client, django_assert_num_queries, curso_publicado):
    AjustesSitio.cargar()
    with django_assert_num_queries(6):
        assert client.get("/cursos/python-desde-cero/").status_code == 200
