"""El progreso (etapa 40): marcar lecciones, la barra del curso, «Continuar» y «Mis cursos»."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from cursos.models import Curso, Inscripcion, Leccion, LeccionCompletada, Modulo
from cursos.roles import GRUPO_INSTRUCTOR

pytestmark = pytest.mark.django_db

Usuario = get_user_model()


def todas(curso):
    """Las lecciones del curso en el orden en que se ven."""
    return list(Leccion.objects.filter(modulo__curso=curso).order_by("modulo__orden", "modulo__id", "orden", "id"))


def completar(client, leccion, marcar="si"):
    datos = {} if marcar is None else {"marcar": marcar}
    return client.post(reverse("cursos:completar", args=[leccion.modulo.curso.slug, leccion.pk]), datos)


@pytest.fixture
def inscripcion(alumno, inscrito_en_sesion):
    return Inscripcion.objects.get(alumno=alumno)


@pytest.fixture
def instructor(db):
    usuario = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    usuario.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    return usuario


@pytest.fixture
def otra_persona(db):
    return Usuario.objects.create_user(username="otra", password="clave-de-prueba-123")


def marcar_hechas(inscripcion, *lecciones):
    for una in lecciones:
        LeccionCompletada.objects.create(inscripcion=inscripcion, leccion=una)


def pagina_del_curso(client, curso):
    return client.get(curso.get_absolute_url()).content.decode()


# ---------- el modelo ----------

def test_una_leccion_no_se_marca_dos_veces_en_la_misma_inscripcion(inscripcion, curso_publicado):
    una = todas(curso_publicado)[0]
    marcar_hechas(inscripcion, una)
    with pytest.raises(IntegrityError), transaction.atomic():
        marcar_hechas(inscripcion, una)


def test_borrar_la_inscripcion_borra_su_avance(inscripcion, curso_publicado):
    marcar_hechas(inscripcion, *todas(curso_publicado)[:2])
    inscripcion.delete()
    assert LeccionCompletada.objects.count() == 0


def test_borrar_una_leccion_borra_sus_marcas_y_no_las_de_las_demas(inscripcion, curso_publicado):
    primera, segunda = todas(curso_publicado)[:2]
    marcar_hechas(inscripcion, primera, segunda)
    primera.delete()
    assert list(LeccionCompletada.objects.values_list("leccion_id", flat=True)) == [segunda.pk]


def test_la_marca_se_lee_como_una_frase(inscripcion, curso_publicado):
    una = todas(curso_publicado)[0]
    marcar_hechas(inscripcion, una)
    assert str(LeccionCompletada.objects.get()) == f"ana: {una.titulo}"


# ---------- marcar y desmarcar ----------

def test_marcar_una_leccion_la_deja_completada_y_vuelve_a_la_leccion(inscrito_en_sesion, inscripcion, curso_publicado):
    una = todas(curso_publicado)[0]
    respuesta = completar(inscrito_en_sesion, una)
    assert respuesta.status_code == 302
    assert respuesta["Location"] == una.get_absolute_url()
    marca = LeccionCompletada.objects.get()
    assert (marca.inscripcion, marca.leccion) == (inscripcion, una)


def test_marcar_dos_veces_la_misma_leccion_no_duplica_ni_falla(inscrito_en_sesion, curso_publicado):
    una = todas(curso_publicado)[0]
    completar(inscrito_en_sesion, una)
    assert completar(inscrito_en_sesion, una).status_code == 302
    assert LeccionCompletada.objects.count() == 1


def test_desmarcar_quita_la_marca(inscrito_en_sesion, inscripcion, curso_publicado):
    una = todas(curso_publicado)[0]
    marcar_hechas(inscripcion, una)
    assert completar(inscrito_en_sesion, una, "no").status_code == 302
    assert LeccionCompletada.objects.count() == 0


def test_desmarcar_una_leccion_que_no_estaba_marcada_no_falla(inscrito_en_sesion, curso_publicado):
    assert completar(inscrito_en_sesion, todas(curso_publicado)[0], "no").status_code == 302


def test_desmarcar_dos_veces_deja_igual_que_una(inscrito_en_sesion, inscripcion, curso_publicado):
    primera, segunda = todas(curso_publicado)[:2]
    marcar_hechas(inscripcion, primera, segunda)
    completar(inscrito_en_sesion, primera, "no")
    completar(inscrito_en_sesion, primera, "no")
    assert list(LeccionCompletada.objects.values_list("leccion_id", flat=True)) == [segunda.pk]  # un doble clic no deshace dos veces


@pytest.mark.parametrize("valor", [None, "", "quizas", "SI", "1"])
def test_sin_decir_si_se_marca_o_se_desmarca_da_400_y_no_cambia_nada(inscrito_en_sesion, inscripcion, curso_publicado, valor):
    una = todas(curso_publicado)[0]
    marcar_hechas(inscripcion, una)
    assert completar(inscrito_en_sesion, una, valor).status_code == 400
    assert LeccionCompletada.objects.count() == 1


def test_marcar_no_funciona_con_get(inscrito_en_sesion, curso_publicado):
    una = todas(curso_publicado)[0]
    assert inscrito_en_sesion.get(reverse("cursos:completar", args=[curso_publicado.slug, una.pk])).status_code == 405
    assert LeccionCompletada.objects.count() == 0


def test_un_anonimo_que_intenta_marcar_va_a_entrar_y_no_marca_nada(client, curso_publicado):
    respuesta = completar(client, todas(curso_publicado)[0])
    assert respuesta.status_code == 302
    assert respuesta["Location"].startswith(reverse("cuentas:entrar"))
    assert LeccionCompletada.objects.count() == 0


def test_quien_no_esta_inscrito_no_puede_marcar(client, alumno, curso_publicado):
    client.force_login(alumno)
    respuesta = completar(client, todas(curso_publicado)[0])
    assert respuesta.status_code == 302
    assert respuesta["Location"] == curso_publicado.get_absolute_url()
    assert LeccionCompletada.objects.count() == 0


def test_el_dueno_no_guarda_progreso_y_se_le_avisa(admin_client, curso_publicado):
    una = todas(curso_publicado)[0]
    respuesta = completar(admin_client, una)
    assert respuesta.status_code == 302
    assert LeccionCompletada.objects.count() == 0
    assert "tu progreso no se guarda" in admin_client.get(una.get_absolute_url()).content.decode()


def test_el_instructor_del_curso_no_guarda_progreso(client, instructor, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    client.force_login(instructor)
    assert completar(client, todas(curso_publicado)[0]).status_code == 302
    assert LeccionCompletada.objects.count() == 0


def test_no_se_marca_una_leccion_de_otro_curso_con_la_direccion_de_este(inscrito_en_sesion, alumno, curso_publicado):
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", publicado=True)
    ajena = Leccion.objects.create(modulo=Modulo.objects.create(curso=otro, titulo="M", orden=1), titulo="Ajena", orden=1)
    respuesta = inscrito_en_sesion.post(reverse("cursos:completar", args=[curso_publicado.slug, ajena.pk]), {"marcar": "si"})
    assert respuesta.status_code == 404
    assert LeccionCompletada.objects.count() == 0


def test_no_se_marca_con_la_inscripcion_de_otro_curso(inscrito_en_sesion, alumno, curso_publicado):
    # inscrita en el curso B, no puede marcar lecciones del curso A (sin inscripción en A, la mandan a inscribirse)
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", publicado=True)
    Inscripcion.objects.filter(alumno=alumno).delete()
    Inscripcion.objects.create(alumno=alumno, curso=otro)
    completar(inscrito_en_sesion, todas(curso_publicado)[0])
    assert LeccionCompletada.objects.count() == 0


def test_la_marca_de_una_persona_no_se_ve_en_la_otra(client, alumno, otra_persona, curso_publicado, inscrito_en_sesion, inscripcion):
    marcar_hechas(inscripcion, todas(curso_publicado)[0])
    Inscripcion.objects.create(alumno=otra_persona, curso=curso_publicado)
    client.force_login(otra_persona)
    assert "0 de 4 lecciones" in pagina_del_curso(client, curso_publicado)


def test_marcar_en_un_borrador_da_404(inscrito_en_sesion, curso_publicado):
    una = todas(curso_publicado)[0]
    curso_publicado.publicado = False
    curso_publicado.save()
    assert completar(inscrito_en_sesion, una).status_code == 404


# ---------- la página de la lección ----------

def test_la_leccion_pendiente_ofrece_marcarla_y_dice_cuantas_lleva(inscrito_en_sesion, curso_publicado, formulario_de):
    una = todas(curso_publicado)[0]
    html = inscrito_en_sesion.get(una.get_absolute_url()).content.decode()
    formulario = formulario_de(html, reverse("cursos:completar", args=[curso_publicado.slug, una.pk]))
    assert "Marcar como completada" in formulario
    assert 'name="marcar" value="si"' in formulario
    assert "csrfmiddlewaretoken" in formulario  # dentro de ESE formulario (el de «Salir» ya trae uno propio)
    assert "Llevas 0 de 4 lecciones." in html
    assert "Lección completada" not in html


def test_la_leccion_completada_lo_dice_y_ofrece_desmarcarla(inscrito_en_sesion, inscripcion, curso_publicado):
    primera, segunda = todas(curso_publicado)[:2]
    marcar_hechas(inscripcion, primera)
    html = inscrito_en_sesion.get(primera.get_absolute_url()).content.decode()
    assert "✓ Lección completada" in html
    assert 'name="marcar" value="no"' in html
    assert "Llevas 1 de 4 lecciones." in html
    # y la segunda, que no marcó, sigue pendiente aunque la primera esté hecha
    assert "Marcar como completada" in inscrito_en_sesion.get(segunda.get_absolute_url()).content.decode()


def test_el_dueno_ve_en_la_leccion_que_su_progreso_no_se_guarda_y_no_ve_el_boton(admin_client, curso_publicado):
    html = admin_client.get(todas(curso_publicado)[0].get_absolute_url()).content.decode()
    assert "tu progreso no se guarda" in html
    assert "Marcar como completada" not in html


# ---------- la página del curso ----------

def test_sin_avance_la_barra_esta_en_cero_y_el_boton_dice_empezar(inscrito_en_sesion, curso_publicado):
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "0 de 4 lecciones · 0 %" in html
    assert '<progress max="4" value="0">' in html
    assert "Empezar el curso" in html
    assert f'href="{todas(curso_publicado)[0].get_absolute_url()}">Empezar el curso' in html


def test_con_avance_la_barra_lo_cuenta_y_continuar_lleva_a_la_primera_pendiente(inscrito_en_sesion, inscripcion, curso_publicado):
    primera, segunda = todas(curso_publicado)[:2]
    marcar_hechas(inscripcion, primera)
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "1 de 4 lecciones · 25 %" in html
    assert f'href="{segunda.get_absolute_url()}">Continuar con «{segunda.titulo}»' in html


def test_continuar_lleva_a_la_primera_pendiente_aunque_haya_hechas_mas_adelante(inscrito_en_sesion, inscripcion, curso_publicado):
    una, dos, tres, cuatro = todas(curso_publicado)
    marcar_hechas(inscripcion, una, tres)
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert f'href="{dos.get_absolute_url()}">Continuar' in html


def test_solo_las_lecciones_hechas_llevan_la_marca(inscrito_en_sesion, inscripcion, curso_publicado):
    una, dos, tres, cuatro = todas(curso_publicado)
    marcar_hechas(inscripcion, una, tres)
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert html.count('class="hecha"') == 2
    for hecha in (una, tres):
        assert f'<a href="{hecha.get_absolute_url()}">{hecha.titulo}</a> <span class="hecha"' in html
    for pendiente in (dos, cuatro):
        assert f'<a href="{pendiente.get_absolute_url()}">{pendiente.titulo}</a> <span class="hecha"' not in html


def test_con_todas_hechas_dice_curso_terminado_y_lleva_al_principio(inscrito_en_sesion, inscripcion, curso_publicado):
    lecciones = todas(curso_publicado)
    marcar_hechas(inscripcion, *lecciones)
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "4 de 4 lecciones · 100 %" in html
    assert f'href="{lecciones[0].get_absolute_url()}">¡Curso terminado!' in html


def test_si_el_dueno_agrega_una_leccion_el_curso_deja_de_estar_terminado(inscrito_en_sesion, inscripcion, curso_publicado):
    marcar_hechas(inscripcion, *todas(curso_publicado))
    nueva = Leccion.objects.create(modulo=curso_publicado.modulos.last(), titulo="Lección nueva", orden=9)
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "4 de 5 lecciones · 80 %" in html
    assert "¡Curso terminado!" not in html
    assert f'href="{nueva.get_absolute_url()}">Continuar con «Lección nueva»' in html


def test_una_marca_de_una_leccion_que_se_paso_a_otro_curso_ya_no_cuenta(inscrito_en_sesion, inscripcion, curso_publicado):
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", publicado=True)
    modulo_ajeno = Modulo.objects.create(curso=otro, titulo="M", orden=1)
    lecciones = todas(curso_publicado)
    marcar_hechas(inscripcion, *lecciones)
    Leccion.objects.filter(pk=lecciones[0].pk).update(modulo=modulo_ajeno)  # la lección ya no es de este curso, pero su marca sigue en la base
    assert "3 de 3 lecciones · 100 %" in pagina_del_curso(inscrito_en_sesion, curso_publicado)


def test_si_el_dueno_borra_una_leccion_ya_hecha_el_porcentaje_no_pasa_de_cien(inscrito_en_sesion, inscripcion, curso_publicado):
    lecciones = todas(curso_publicado)
    marcar_hechas(inscripcion, *lecciones)
    lecciones[0].delete()
    assert "3 de 3 lecciones · 100 %" in pagina_del_curso(inscrito_en_sesion, curso_publicado)


@pytest.mark.parametrize("hechas, texto", [(1, "1 de 3 lecciones · 33 %"), (2, "2 de 3 lecciones · 67 %")])
def test_el_porcentaje_se_redondea_al_entero_mas_cercano(inscrito_en_sesion, inscripcion, curso_publicado, hechas, texto):
    todas(curso_publicado)[3].delete()  # quedan 3 lecciones
    marcar_hechas(inscripcion, *todas(curso_publicado)[:hechas])
    assert texto in pagina_del_curso(inscrito_en_sesion, curso_publicado)


def test_un_curso_sin_lecciones_no_divide_por_cero_ni_ofrece_boton(client, alumno, curso):
    curso.publicado = True
    curso.save()
    Inscripcion.objects.create(alumno=alumno, curso=curso)
    client.force_login(alumno)
    html = pagina_del_curso(client, curso)
    assert "0 de 0 lecciones · 0 %" in html
    assert "Empezar el curso" not in html and "Continuar" not in html


def test_el_dueno_no_ve_la_barra_de_progreso(admin_client, curso_publicado):
    html = pagina_del_curso(admin_client, curso_publicado)
    assert "<progress" not in html and "lecciones · " not in html


def test_un_anonimo_y_quien_no_esta_inscrito_no_ven_progreso_ni_marcas(client, alumno, curso_publicado):
    assert "<progress" not in pagina_del_curso(client, curso_publicado)
    client.force_login(alumno)
    html = pagina_del_curso(client, curso_publicado)
    assert "<progress" not in html and 'class="hecha"' not in html


def test_el_avance_de_un_curso_no_cambia_el_de_otro(inscrito_en_sesion, inscripcion, alumno, curso_publicado):
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", publicado=True)
    modulo = Modulo.objects.create(curso=otro, titulo="M", orden=1)
    ajena = Leccion.objects.create(modulo=modulo, titulo="De otro", orden=1)
    otra_inscripcion = Inscripcion.objects.create(alumno=alumno, curso=otro)
    marcar_hechas(otra_inscripcion, ajena)
    assert "0 de 4 lecciones" in pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "1 de 1 lección · 100 %" in pagina_del_curso(inscrito_en_sesion, otro)  # en singular


def test_la_pagina_del_curso_gasta_las_mismas_consultas_con_poco_avance_que_con_mucho(inscrito_en_sesion, inscripcion, curso_publicado):
    pagina_del_curso(inscrito_en_sesion, curso_publicado)  # la primera visita llena cachés: no se mide
    with CaptureQueriesContext(connection) as sin_avance:
        pagina_del_curso(inscrito_en_sesion, curso_publicado)
    marcar_hechas(inscripcion, *todas(curso_publicado))
    with CaptureQueriesContext(connection) as con_avance:
        pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert len(con_avance) == len(sin_avance)


# ---------- «Mis cursos» ----------

def test_mi_cuenta_sin_inscripciones_invita_a_ver_el_catalogo(client, alumno):
    client.force_login(alumno)
    html = client.get(reverse("cuentas:mi_cuenta")).content.decode()
    assert "Todavía no estás inscrito en ningún curso" in html
    assert reverse("cursos:catalogo") in html


def test_mi_cuenta_lista_mis_cursos_con_su_avance(inscrito_en_sesion, inscripcion, curso_publicado):
    marcar_hechas(inscripcion, *todas(curso_publicado)[:2])
    html = inscrito_en_sesion.get(reverse("cuentas:mi_cuenta")).content.decode()
    assert "Mis cursos" in html
    assert f'href="{curso_publicado.get_absolute_url()}">{curso_publicado.titulo}</a>' in html
    assert "2 de 4 lecciones · 50 %" in html


def test_mi_cuenta_cuenta_bien_con_varios_modulos_y_varias_marcas(inscrito_en_sesion, inscripcion, curso_publicado):
    # dos uniones (lecciones y marcas) no deben multiplicarse entre sí: 4 lecciones y 3 marcas dan «3 de 4», no 12
    marcar_hechas(inscripcion, *todas(curso_publicado)[:3])
    assert "3 de 4 lecciones · 75 %" in inscrito_en_sesion.get(reverse("cuentas:mi_cuenta")).content.decode()


def test_mi_cuenta_ordena_los_cursos_por_titulo(client, alumno, curso_publicado):
    zeta = Curso.objects.create(titulo="Zeta", slug="zeta", resumen="x", publicado=True)
    Inscripcion.objects.create(alumno=alumno, curso=zeta)
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    client.force_login(alumno)
    html = client.get(reverse("cuentas:mi_cuenta")).content.decode()
    assert html.index("Python desde cero") < html.index("Zeta")


def test_mi_cuenta_no_muestra_borradores_ni_cursos_de_otras_personas(client, alumno, otra_persona, curso_publicado):
    borrador = Curso.objects.create(titulo="Borrador oculto", slug="borrador", resumen="x", publicado=False)
    Inscripcion.objects.create(alumno=alumno, curso=borrador)
    Inscripcion.objects.create(alumno=otra_persona, curso=curso_publicado)
    client.force_login(alumno)
    html = client.get(reverse("cuentas:mi_cuenta")).content.decode()
    assert "Borrador oculto" not in html
    assert "Python desde cero" not in html


def test_mi_cuenta_no_hace_una_consulta_por_curso(client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    client.force_login(alumno)
    client.get(reverse("cuentas:mi_cuenta"))  # la primera visita llena cachés: no se mide
    with CaptureQueriesContext(connection) as uno:
        client.get(reverse("cuentas:mi_cuenta"))
    for numero in range(5):
        extra = Curso.objects.create(titulo=f"Extra {numero}", slug=f"extra-{numero}", resumen="x", publicado=True)
        Inscripcion.objects.create(alumno=alumno, curso=extra)
    with CaptureQueriesContext(connection) as seis:
        client.get(reverse("cuentas:mi_cuenta"))
    assert len(seis) == len(uno)


# ---------- el panel ----------

@pytest.mark.panel
def test_la_lista_de_inscripciones_muestra_el_avance_de_cada_persona(admin_client, inscripcion, curso_publicado):
    marcar_hechas(inscripcion, *todas(curso_publicado)[:3])
    html = admin_client.get("/admin/cursos/inscripcion/").content.decode()
    assert "3 de 4" in html


@pytest.mark.panel
def test_la_lista_de_inscripciones_sigue_sin_una_consulta_por_fila_con_avance(admin_client, inscripcion, curso_publicado):
    marcar_hechas(inscripcion, *todas(curso_publicado))
    admin_client.get("/admin/cursos/inscripcion/")  # la primera visita llena cachés: no se mide
    with CaptureQueriesContext(connection) as una_fila:
        admin_client.get("/admin/cursos/inscripcion/")
    for numero in range(6):
        persona = Usuario.objects.create_user(username=f"p{numero}", password="clave-de-prueba-123")
        otra = Inscripcion.objects.create(alumno=persona, curso=curso_publicado)
        marcar_hechas(otra, *todas(curso_publicado)[:2])
    with CaptureQueriesContext(connection) as siete_filas:
        admin_client.get("/admin/cursos/inscripcion/")
    assert len(siete_filas) == len(una_fila)


@pytest.mark.panel
def test_al_editar_una_inscripcion_el_dueno_ve_las_lecciones_que_completo(admin_client, inscripcion, curso_publicado):
    primera = todas(curso_publicado)[0]
    marcar_hechas(inscripcion, primera)
    html = admin_client.get(f"/admin/cursos/inscripcion/{inscripcion.pk}/change/").content.decode()
    assert primera.titulo in html
    assert "completadas-TOTAL_FORMS" in html


@pytest.mark.panel
def test_el_panel_no_ofrece_agregar_lecciones_completadas_a_mano(admin_client, inscripcion, curso_publicado):
    html = admin_client.get(f"/admin/cursos/inscripcion/{inscripcion.pk}/change/").content.decode()
    assert 'name="completadas-MAX_NUM_FORMS" value="0"' in html  # el máximo de filas nuevas es cero: no hay «Agregar otra»


@pytest.mark.panel
def test_el_panel_ignora_una_leccion_completada_agregada_a_mano(admin_client, inscripcion, curso_publicado):
    datos = {
        "alumno": inscripcion.alumno_id, "curso": inscripcion.curso_id, "origen": inscripcion.origen,
        "completadas-TOTAL_FORMS": 1, "completadas-INITIAL_FORMS": 0, "completadas-MIN_NUM_FORMS": 0, "completadas-MAX_NUM_FORMS": 0,
        "completadas-0-leccion": todas(curso_publicado)[0].pk, "completadas-0-inscripcion": inscripcion.pk,
    }
    admin_client.post(f"/admin/cursos/inscripcion/{inscripcion.pk}/change/", datos)
    assert LeccionCompletada.objects.count() == 0


@pytest.mark.panel
def test_al_crear_una_inscripcion_no_se_muestra_el_avance(admin_client):
    html = admin_client.get("/admin/cursos/inscripcion/add/").content.decode()
    assert "completadas-TOTAL_FORMS" not in html


@pytest.mark.panel
def test_el_dueno_reinicia_el_avance_quitando_una_leccion_completada_desde_el_panel(admin_client, inscripcion, curso_publicado):
    primera, segunda = todas(curso_publicado)[:2]
    marcar_hechas(inscripcion, primera, segunda)
    marca = LeccionCompletada.objects.get(leccion=primera)
    datos = {
        "alumno": inscripcion.alumno_id, "curso": inscripcion.curso_id, "origen": inscripcion.origen,
        "completadas-TOTAL_FORMS": 2, "completadas-INITIAL_FORMS": 2, "completadas-MIN_NUM_FORMS": 0, "completadas-MAX_NUM_FORMS": 0,
        "completadas-0-id": marca.pk, "completadas-0-inscripcion": inscripcion.pk, "completadas-0-DELETE": "on",
        "completadas-1-id": LeccionCompletada.objects.get(leccion=segunda).pk, "completadas-1-inscripcion": inscripcion.pk,
    }
    assert admin_client.post(f"/admin/cursos/inscripcion/{inscripcion.pk}/change/", datos).status_code == 302
    assert list(LeccionCompletada.objects.values_list("leccion_id", flat=True)) == [segunda.pk]


@pytest.mark.panel
def test_un_instructor_borra_un_modulo_con_lecciones_ya_completadas(client, instructor, inscripcion, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    modulo = curso_publicado.modulos.first()
    marcar_hechas(inscripcion, *modulo.lecciones.all())
    client.force_login(instructor)
    respuesta = client.post(f"/admin/cursos/modulo/{modulo.pk}/delete/", {"post": "yes"})
    assert respuesta.status_code == 302  # el avance que cuelga de esas lecciones no le estorba (ni le muestra nada de otras personas)
    assert not Modulo.objects.filter(pk=modulo.pk).exists()
    assert LeccionCompletada.objects.count() == 0
