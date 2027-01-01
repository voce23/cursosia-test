"""La página de un curso, el índice de su lección y el inicio con los cursos recientes (etapa 60).

Lo que ve el público sale de lo que el dueño escribe en el panel: «lo que aprenderás», los requisitos, la descripción, los módulos y las lecciones.
"""
import re

import pytest

from cursos.models import Curso, Inscripcion, Leccion, Modulo
from cursos.views import indice_del_curso
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db


def pagina_del_curso(client, curso):
    return client.get(curso.get_absolute_url()).content.decode()


def pagina_de_leccion(client, leccion):
    return client.get(leccion.get_absolute_url())


def lecciones_de(curso):
    return list(Leccion.objects.filter(modulo__curso=curso).order_by("modulo__orden", "modulo__id", "orden", "id"))


# ---------- «lo que aprenderás», requisitos y descripción: editables, y solo salen si tienen texto ----------


def test_los_puntos_son_las_lineas_con_texto_sin_espacios_de_mas():
    curso = Curso(lo_que_aprenderas="  Crear una página web  \n\n   \nPublicarla en internet\r\n", requisitos="")
    assert curso.puntos_que_aprenderas == ["Crear una página web", "Publicarla en internet"]
    assert curso.puntos_de_requisitos == []


def test_lo_que_aprenderas_sale_como_lista_cuando_el_dueno_lo_escribio(client, curso_publicado):
    curso_publicado.lo_que_aprenderas = "Crear una página web\nPublicarla en internet"
    curso_publicado.save()
    html = pagina_del_curso(client, curso_publicado)
    assert "<h2>Lo que aprenderás</h2>" in html
    assert "<li>Crear una página web</li>" in html and "<li>Publicarla en internet</li>" in html


def test_sin_texto_no_aparecen_ni_lo_que_aprenderas_ni_requisitos_ni_descripcion(client, curso_publicado):
    html = pagina_del_curso(client, curso_publicado)
    for titulo in ("Lo que aprenderás", "Requisitos", "Descripción"):
        assert f"<h2>{titulo}</h2>" not in html


def test_los_requisitos_y_la_descripcion_salen_cuando_existen(client, curso_publicado):
    curso_publicado.requisitos = "Una computadora con internet"
    curso_publicado.descripcion = "Primer párrafo.\n\nSegundo párrafo."
    curso_publicado.save()
    html = pagina_del_curso(client, curso_publicado)
    assert "<h2>Requisitos</h2>" in html and "<li>Una computadora con internet</li>" in html
    assert "<h2>Descripción</h2>" in html and "<p>Primer párrafo.</p>" in html


def test_el_texto_que_escribe_el_dueno_no_ejecuta_html(client, curso_publicado):
    curso_publicado.lo_que_aprenderas = "<script>alert(1)</script>"
    curso_publicado.requisitos = "<img src=x onerror=alert(2)>"
    curso_publicado.save()
    html = pagina_del_curso(client, curso_publicado)
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<img src=x" not in html


@pytest.mark.panel
def test_el_dueno_escribe_lo_que_aprenderas_y_los_requisitos_desde_el_panel(admin_client):
    datos = {
        "titulo": "Curso nuevo", "slug": "curso-nuevo", "resumen": "Resumen", "descripcion": "", "precio": "0", "publicado": "on",
        "lo_que_aprenderas": "Punto uno\nPunto dos", "requisitos": "Saber leer",
        "modulos-TOTAL_FORMS": "0", "modulos-INITIAL_FORMS": "0", "modulos-MIN_NUM_FORMS": "0", "modulos-MAX_NUM_FORMS": "1000",
    }
    assert admin_client.post("/admin/cursos/curso/add/", datos).status_code == 302
    curso = Curso.objects.get(slug="curso-nuevo")
    assert curso.puntos_que_aprenderas == ["Punto uno", "Punto dos"] and curso.puntos_de_requisitos == ["Saber leer"]


# ---------- la franja de arriba y la tarjeta de compra ----------


def test_la_pagina_del_curso_tiene_un_solo_titulo_principal_y_su_ruta_de_regreso(client, curso_publicado):
    html = pagina_del_curso(client, curso_publicado)
    assert len(re.findall(r"<h1[\s>]", html)) == 1
    assert '<a href="/cursos/">Cursos</a>' in html  # de vuelta al catálogo


def test_la_franja_dice_el_instructor_solo_si_tiene_nombre_completo(client, curso_publicado, django_user_model):
    sin_nombre = django_user_model.objects.create_user(username="usuario-privado-51", password="x")
    curso_publicado.instructor = sin_nombre
    curso_publicado.save()
    html = pagina_del_curso(client, curso_publicado)
    assert "Por " not in html.split('class="banda-datos"')[1].split("</section>")[0] and "usuario-privado-51" not in html
    sin_nombre.first_name, sin_nombre.last_name = "Mariana", "Quispe"
    sin_nombre.save()
    assert "<span>Por Mariana Quispe</span>" in pagina_del_curso(client, curso_publicado)


def test_la_tarjeta_de_compra_va_antes_que_el_temario_para_quedar_arriba_en_el_celular(client, curso_publicado):
    html = pagina_del_curso(client, curso_publicado)
    assert html.index('class="tarjeta-compra"') < html.index("Contenido del curso")
    assert html.count("Contenido del curso") == 1


def test_la_tarjeta_muestra_gratis_o_el_precio_con_la_moneda(client, curso_publicado):
    assert '<p class="compra-precio">Gratis</p>' in pagina_del_curso(client, curso_publicado)
    curso_publicado.precio = "49.90"
    curso_publicado.save()
    assert '<p class="compra-precio">49,90 Bs</p>' in pagina_del_curso(client, curso_publicado)


def test_la_tarjeta_usa_la_portada_si_existe_y_si_no_las_iniciales(client, curso_publicado):
    assert f'class="portada-vacia portada-{curso_publicado.variante_de_portada}"' in pagina_del_curso(client, curso_publicado)
    Curso.objects.filter(pk=curso_publicado.pk).update(imagen="portadas/curso-x.png")
    assert '/cursos/python-desde-cero/portada/?v=curso-x"' in pagina_del_curso(client, Curso.objects.get(pk=curso_publicado.pk))


def test_que_incluye_el_curso_sale_de_lo_que_tiene_de_verdad(client, curso_publicado):
    html = pagina_del_curso(client, curso_publicado)
    assert "<li>4 lecciones en 2 módulos</li>" in html
    assert "de contenido</li>" not in html and "Guías para descargar" not in html  # sin minutos ni guías no se promete nada de eso
    una, otra = lecciones_de(curso_publicado)[:2]
    Leccion.objects.filter(pk=una.pk).update(minutos=45, guia_pdf="guias/a.pdf")
    Leccion.objects.filter(pk=otra.pk).update(minutos=30, guia_epub="guias/b.epub")
    html = pagina_del_curso(client, curso_publicado)
    assert "<li>1 h 15 min de contenido</li>" in html
    assert "<li>Guías para descargar (PDF y EPUB)</li>" in html


# ---------- el temario plegable ----------


def test_cada_modulo_es_un_plegable_con_sus_lecciones_y_minutos_y_solo_el_primero_abierto(client, curso_publicado):
    for leccion, minutos in zip(lecciones_de(curso_publicado), (10, 20, 30, 5)):
        Leccion.objects.filter(pk=leccion.pk).update(minutos=minutos)
    html = pagina_del_curso(client, curso_publicado)
    assert html.count('<details class="modulo"') == 2
    assert '<details class="modulo" open>' in html and html.count(" open>") == 1
    assert "2 lecciones · 30 min" in html and "2 lecciones · 35 min" in html  # 10 + 20 y 30 + 5


def test_un_curso_sin_modulos_lo_dice_y_no_dibuja_plegables(client, curso):
    curso.publicado = True
    curso.save()
    html = pagina_del_curso(client, curso)
    assert "Este curso todavía no tiene módulos." in html and 'class="modulo"' not in html


def test_los_modulos_salen_en_su_orden(client, curso_publicado):
    uno, dos = Modulo.objects.filter(curso=curso_publicado).order_by("orden")
    Modulo.objects.filter(pk=dos.pk).update(titulo="Bloque que va primero", orden=1)
    Modulo.objects.filter(pk=uno.pk).update(titulo="Bloque que va después", orden=3)  # se cambia el orden, no el momento en que se crearon
    html = pagina_del_curso(client, curso_publicado)
    assert html.index("1. Bloque que va primero") < html.index("2. Bloque que va después")


# ---------- el índice al lado de la lección ----------


def test_la_leccion_trae_el_indice_del_curso_con_todas_sus_lecciones_en_orden(inscrito_en_sesion, curso_publicado):
    todas = lecciones_de(curso_publicado)
    html = pagina_de_leccion(inscrito_en_sesion, todas[0]).content.decode()
    indice = html.split('class="indice-curso"')[1]
    assert "Contenido del curso" in indice
    posiciones = [indice.index(f'href="{una.get_absolute_url()}"') for una in todas]
    assert posiciones == sorted(posiciones)  # todas están, y en el mismo orden del curso
    assert "1. Primeros pasos" in indice and "2. Tu primera página" in indice


def test_el_indice_marca_la_leccion_actual_y_solo_esa(inscrito_en_sesion, curso_publicado):
    todas = lecciones_de(curso_publicado)
    indice = pagina_de_leccion(inscrito_en_sesion, todas[2]).content.decode().split('class="indice-curso"')[1]
    assert indice.count('aria-current="page"') == 1
    assert f'<a href="{todas[2].get_absolute_url()}" aria-current="page">' in indice
    assert indice.count('<li class="actual">') == 1


def test_el_indice_marca_las_completadas_y_cuenta_el_avance_del_alumno(inscrito_en_sesion, alumno, curso_publicado):
    todas = lecciones_de(curso_publicado)
    inscripcion = Inscripcion.objects.get(alumno=alumno, curso=curso_publicado)
    inscripcion.completadas.create(leccion=todas[0])
    inscripcion.completadas.create(leccion=todas[3])
    indice = pagina_de_leccion(inscrito_en_sesion, todas[1]).content.decode().split('class="indice-curso"')[1]
    assert indice.count('indice-marca hecha') == 2 and indice.count("(completada)") == 2
    assert "<p>2 de 4 lecciones</p>" in indice and '<progress max="4" value="2">' in indice


def test_quien_mira_como_parte_del_equipo_ve_el_indice_sin_avance(admin_client, curso_publicado):
    indice = pagina_de_leccion(admin_client, lecciones_de(curso_publicado)[0]).content.decode().split('class="indice-curso"')[1]
    assert "<progress" not in indice and "indice-marca hecha" not in indice
    assert indice.count('class="indice-modulo"') == 2 and indice.count("<li>") + indice.count('<li class="actual">') == 4  # 2 módulos y 4 lecciones


def test_el_indice_no_agrega_consultas_por_tener_mas_lecciones(inscrito_en_sesion, curso_publicado):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    una = lecciones_de(curso_publicado)[0]

    def consultas():
        with CaptureQueriesContext(connection) as capturadas:
            assert pagina_de_leccion(inscrito_en_sesion, una).status_code == 200
        return len(capturadas)

    consultas()  # la primera visita crea filas (los ajustes): no se mide
    con_cuatro = consultas()
    modulo = Modulo.objects.filter(curso=curso_publicado).first()
    for numero in range(10):
        Leccion.objects.create(modulo=modulo, titulo=f"Extra {numero}", orden=10 + numero)
    assert consultas() == con_cuatro  # 14 lecciones y el índice con todas: las mismas consultas que con 4 (sale de la lista que la página ya traía)


def test_indice_del_curso_agrupa_por_modulo_y_numera_de_corrido(curso_publicado):
    todas = lecciones_de(curso_publicado)
    indice = indice_del_curso(todas, todas[2].pk, {todas[0].pk})
    assert [len(g["lecciones"]) for g in indice] == [2, 2]
    assert [i["numero"] for g in indice for i in g["lecciones"]] == [1, 2, 3, 4]  # la numeración sigue entre módulos, como «Lección N de M»
    assert [i["actual"] for g in indice for i in g["lecciones"]] == [False, False, True, False]
    assert [i["hecha"] for g in indice for i in g["lecciones"]] == [True, False, False, False]


# ---------- el inicio con los cursos recientes ----------


def publicar(titulo, slug, **datos):
    return Curso.objects.create(titulo=titulo, slug=slug, resumen=f"Resumen de {titulo}", publicado=True, **datos)


def test_el_inicio_trae_los_cinco_cursos_publicados_mas_recientes_y_solo_el_quinto_es_de_pantalla_muy_ancha(client):
    for numero in range(6):
        publicar(f"Curso {numero}", f"curso-{numero}")
    publicar("Borrador", "borrador").__class__.objects.filter(slug="borrador").update(publicado=False)
    html = client.get("/").content.decode()
    seccion = html.split('class="cursos-inicio"')[1].split("</section>")[0]
    assert seccion.count("tarjeta-curso") == 5 and seccion.count("solo-muy-ancha") == 1  # 5 cursos; el quinto solo se ve donde caben 5 columnas
    assert seccion.index("solo-muy-ancha") < seccion.index("Curso 1<") and "Curso 0<" not in seccion and "Borrador" not in seccion
    assert [seccion.index(f"Curso {n}<") for n in (5, 4, 3, 2, 1)] == sorted(seccion.index(f"Curso {n}<") for n in (5, 4, 3, 2, 1))  # del más nuevo al más viejo


def test_el_inicio_sin_cursos_no_muestra_la_seccion(client):
    assert 'class="cursos-inicio"' not in client.get("/").content.decode()


def test_el_dueno_puede_ocultar_los_cursos_del_inicio(client):
    publicar("Curso visible", "visible")
    ajustes = AjustesSitio.cargar()
    ajustes.mostrar_cursos_en_inicio = False
    ajustes.save()
    assert "Curso visible" not in client.get("/").content.decode()


def test_el_titulo_de_los_cursos_del_inicio_es_editable_y_vacio_no_sale(client):
    publicar("Curso visible", "visible")
    assert "<h2>Cursos recientes</h2>" in client.get("/").content.decode()
    ajustes = AjustesSitio.cargar()
    ajustes.titulo_cursos_inicio = "Empieza hoy"
    ajustes.save()
    assert "<h2>Empieza hoy</h2>" in client.get("/").content.decode()
    ajustes.titulo_cursos_inicio = ""
    ajustes.save()
    html = client.get("/").content.decode()
    assert "Empieza hoy" not in html and "<h2>Cursos recientes</h2>" not in html and "Curso visible" in html
    assert "<h2></h2>" not in html  # sin título no queda un encabezado vacío (los lectores de pantalla lo anunciarían)


@pytest.mark.panel
def test_los_ajustes_del_inicio_estan_en_el_panel(admin_client):
    AjustesSitio.cargar()  # la ficha de ajustes existe desde el primer día
    html = admin_client.get("/admin/paginas/ajustessitio/1/change/").content.decode()
    for campo in ("mostrar_cursos_en_inicio", "titulo_cursos_inicio", "texto_catalogo"):
        assert f'name="{campo}"' in html


def test_el_inicio_pone_su_texto_en_la_franja_y_tiene_un_solo_titulo_principal(client):
    ajustes = AjustesSitio.cargar()
    ajustes.nombre_sitio, ajustes.lema, ajustes.texto_inicio = "Academia Andina", "Aprende a tu ritmo", "Pronto abrimos."
    ajustes.save()
    html = client.get("/").content.decode()
    hero = html.split('class="hero"')[1].split("</section>")[0]
    assert "<h1>Academia Andina</h1>" in hero and "Aprende a tu ritmo" in hero and "Pronto abrimos." in hero
    assert len(re.findall(r"<h1[\s>]", html)) == 1
    assert "contenido--angosto" not in html


# ---------- ninguna de estas páginas sigue angosta ----------


def test_el_curso_la_leccion_y_el_inicio_ya_usan_todo_el_ancho(client, inscrito_en_sesion, curso_publicado):
    for direccion in ("/", curso_publicado.get_absolute_url(), lecciones_de(curso_publicado)[0].get_absolute_url()):
        assert "contenido--angosto" not in inscrito_en_sesion.get(direccion).content.decode(), direccion
