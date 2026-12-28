"""La inscripción (etapa 39): quién entra a las lecciones y guías, el botón de los cursos gratis y el bloqueo de los de pago."""
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.db import connection
from django.urls import reverse

from cursos.models import Curso, Inscripcion, Leccion
from cursos.roles import GRUPO_INSTRUCTOR
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
COLORES = {"color_marca": "#2a62ee", "color_fondo": "#f6f7fb"}


def primera_leccion(curso):
    return Leccion.objects.filter(modulo__curso=curso).order_by("modulo__orden", "orden").first()


def entrar_como(client, usuario):
    client.force_login(usuario)
    return client


def direccion_entrar(destino):
    return f"{reverse('cuentas:entrar')}?next={destino}"


@pytest.fixture
def pago(curso_publicado):
    """El mismo curso publicado, pero de pago."""
    curso_publicado.precio = 49
    curso_publicado.save()
    return curso_publicado


@pytest.fixture
def instructor(db):
    usuario = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    usuario.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    return usuario


@pytest.fixture
def otra_persona(db):
    return Usuario.objects.create_user(username="otra", password="clave-de-prueba-123")


# ---------- el modelo ----------

def test_una_persona_no_puede_inscribirse_dos_veces_en_el_mismo_curso(alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    with pytest.raises(IntegrityError), transaction.atomic():
        Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)


def test_dos_personas_si_pueden_inscribirse_en_el_mismo_curso(alumno, otra_persona, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    Inscripcion.objects.create(alumno=otra_persona, curso=curso_publicado)
    assert curso_publicado.inscripciones.count() == 2


def test_un_curso_con_inscritos_no_se_puede_borrar(alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    with pytest.raises(ProtectedError):
        curso_publicado.delete()
    assert Curso.objects.filter(pk=curso_publicado.pk).exists()


def test_al_borrar_a_la_persona_se_borran_sus_inscripciones(alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    alumno.delete()
    assert Inscripcion.objects.count() == 0
    assert Curso.objects.filter(pk=curso_publicado.pk).exists()


def test_la_inscripcion_se_lee_como_una_frase(alumno, curso_publicado):
    assert str(Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)) == "ana en Python desde cero"


def test_el_origen_por_defecto_es_manual(alumno, curso_publicado):
    assert Inscripcion.objects.create(alumno=alumno, curso=curso_publicado).origen == "manual"


# ---------- quién entra a una lección ----------

def test_un_anonimo_es_enviado_a_entrar_y_no_ve_la_leccion(client, curso_publicado):
    una = primera_leccion(curso_publicado)
    respuesta = client.get(una.get_absolute_url())
    assert respuesta.status_code == 302
    assert respuesta["Location"] == direccion_entrar(una.get_absolute_url())


def test_quien_entro_pero_no_esta_inscrito_vuelve_al_curso_con_un_aviso(client, alumno, curso_publicado):
    una = primera_leccion(curso_publicado)
    respuesta = entrar_como(client, alumno).get(una.get_absolute_url(), follow=True)
    assert respuesta.redirect_chain == [(curso_publicado.get_absolute_url(), 302)]
    assert "primero inscríbete en el curso" in respuesta.content.decode()
    assert una.titulo not in respuesta.content.decode().split("Contenido del curso")[0]  # la lección no se mostró


def test_quien_no_esta_inscrito_no_recibe_el_texto_ni_el_video_de_la_leccion(client, alumno, curso_publicado):
    una = primera_leccion(curso_publicado)
    una.contenido = "Texto secreto de la lección"
    una.url_video = "https://www.youtube.com/watch?v=jNQXAC9IVRw"
    una.save()
    html = entrar_como(client, alumno).get(una.get_absolute_url()).content.decode()
    assert html == ""  # una redirección no trae cuerpo


def test_quien_se_inscribio_ve_la_leccion(inscrito_en_sesion, curso_publicado):
    una = primera_leccion(curso_publicado)
    assert inscrito_en_sesion.get(una.get_absolute_url()).status_code == 200


def test_estar_inscrito_en_otro_curso_no_da_acceso_a_este(client, alumno, curso_publicado):
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", publicado=True)
    Inscripcion.objects.create(alumno=alumno, curso=otro)
    una = primera_leccion(curso_publicado)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302


def test_la_inscripcion_de_otra_persona_no_da_acceso(client, alumno, otra_persona, curso_publicado):
    Inscripcion.objects.create(alumno=otra_persona, curso=curso_publicado)
    una = primera_leccion(curso_publicado)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302


def test_el_dueno_ve_la_leccion_sin_inscribirse(admin_client, curso_publicado):
    una = primera_leccion(curso_publicado)
    assert admin_client.get(una.get_absolute_url()).status_code == 200


def test_el_instructor_del_curso_ve_sus_lecciones_sin_inscribirse(client, instructor, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    una = primera_leccion(curso_publicado)
    assert entrar_como(client, instructor).get(una.get_absolute_url()).status_code == 200


def test_un_instructor_no_ve_las_lecciones_de_un_curso_ajeno(client, instructor, curso_publicado):
    una = primera_leccion(curso_publicado)  # el curso no es suyo
    assert entrar_como(client, instructor).get(una.get_absolute_url()).status_code == 302


def test_un_curso_con_instructor_sigue_cerrado_para_quien_no_es_ese_instructor(client, alumno, instructor, curso_publicado):
    curso_publicado.instructor = instructor  # tener instructor no abre el curso a cualquiera
    curso_publicado.save()
    una = primera_leccion(curso_publicado)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302
    assert client.get(guia(una)).status_code == 302


def test_un_miembro_del_equipo_sin_ser_el_instructor_del_curso_tampoco_entra(client, curso_publicado):
    personal = Usuario.objects.create_user(username="staff", password="clave-de-prueba-123", is_staff=True)
    una = primera_leccion(curso_publicado)
    assert entrar_como(client, personal).get(una.get_absolute_url()).status_code == 302


def test_quien_no_tiene_acceso_no_averigua_si_una_leccion_existe(client, alumno, curso_publicado):
    # existente o inventada, la respuesta es la misma: volver al curso (así no se explora qué lecciones hay)
    real = entrar_como(client, alumno).get(primera_leccion(curso_publicado).get_absolute_url())
    falsa = client.get(f"/cursos/{curso_publicado.slug}/leccion/999999/")
    assert (real.status_code, real["Location"]) == (falsa.status_code, falsa["Location"])


def test_un_curso_de_pago_sigue_cerrado_aunque_sea_gratis_para_otros_cursos(client, alumno, pago):
    una = primera_leccion(pago)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302


def test_el_dueno_abre_el_curso_de_pago_inscribiendo_a_mano(client, alumno, pago):
    una = primera_leccion(pago)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302
    Inscripcion.objects.create(alumno=alumno, curso=pago, origen="manual")
    assert client.get(una.get_absolute_url()).status_code == 200


def test_quitar_la_inscripcion_quita_el_acceso(inscrito_en_sesion, alumno, curso_publicado):
    una = primera_leccion(curso_publicado)
    assert inscrito_en_sesion.get(una.get_absolute_url()).status_code == 200
    Inscripcion.objects.filter(alumno=alumno).delete()
    assert inscrito_en_sesion.get(una.get_absolute_url()).status_code == 302


# ---------- quién descarga una guía ----------

@pytest.fixture
def con_guia(curso_publicado):
    from django.core.files.uploadedfile import SimpleUploadedFile

    una = primera_leccion(curso_publicado)
    una.guia_pdf = SimpleUploadedFile("x.pdf", b"%PDF-1.4\n%%EOF\n")
    una.save()
    return una


def guia(leccion):
    return reverse("cursos:guia", args=[leccion.modulo.curso.slug, leccion.pk, "pdf"])


def test_quien_no_esta_inscrito_no_descarga_la_guia(client, alumno, con_guia):
    respuesta = entrar_como(client, alumno).get(guia(con_guia))
    assert respuesta.status_code == 302
    assert respuesta["Location"] == con_guia.modulo.curso.get_absolute_url()
    assert not respuesta.has_header("Content-Disposition")


def test_el_dueno_descarga_la_guia_sin_inscribirse(admin_client, con_guia):
    respuesta = admin_client.get(guia(con_guia))
    assert respuesta.status_code == 200
    assert respuesta.has_header("Content-Disposition")


def test_el_instructor_del_curso_descarga_su_guia(client, instructor, con_guia):
    curso = con_guia.modulo.curso
    curso.instructor = instructor
    curso.save()
    assert entrar_como(client, instructor).get(guia(con_guia)).status_code == 200


def test_la_guia_de_un_curso_de_pago_no_se_entrega_sin_inscripcion(client, alumno, pago):
    from django.core.files.uploadedfile import SimpleUploadedFile

    una = primera_leccion(pago)
    una.guia_pdf = SimpleUploadedFile("x.pdf", b"%PDF-1.4\n%%EOF\n")
    una.save()
    assert entrar_como(client, alumno).get(guia(una)).status_code == 302
    Inscripcion.objects.create(alumno=alumno, curso=pago)
    assert client.get(guia(una)).status_code == 200


# ---------- el botón «Inscribirme» ----------

def inscribirse(client, curso):
    return client.post(reverse("cursos:inscribirse", args=[curso.slug]))


def test_inscribirse_en_un_curso_gratis_crea_la_inscripcion_con_origen_gratis(client, alumno, curso_publicado):
    respuesta = inscribirse(entrar_como(client, alumno), curso_publicado)
    assert respuesta.status_code == 302
    assert respuesta["Location"] == curso_publicado.get_absolute_url()
    inscripcion = Inscripcion.objects.get()
    assert (inscripcion.alumno, inscripcion.curso, inscripcion.origen) == (alumno, curso_publicado, "gratis")


def test_despues_de_inscribirse_se_ve_la_confirmacion_y_las_lecciones(client, alumno, curso_publicado):
    html = entrar_como(client, alumno).post(reverse("cursos:inscribirse", args=[curso_publicado.slug]), follow=True).content.decode()
    assert "Listo: te inscribiste en" in html
    assert "Estás inscrito en este curso." in html
    assert f'href="{primera_leccion(curso_publicado).get_absolute_url()}"' in html


def test_inscribirse_dos_veces_no_duplica_ni_falla(client, alumno, curso_publicado):
    entrar_como(client, alumno)
    inscribirse(client, curso_publicado)
    segunda = inscribirse(client, curso_publicado)
    assert segunda.status_code == 302
    assert Inscripcion.objects.count() == 1


def test_inscribirse_de_nuevo_no_cambia_el_origen_de_una_inscripcion_hecha_a_mano(client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado, origen="manual")
    inscribirse(entrar_como(client, alumno), curso_publicado)
    assert Inscripcion.objects.get().origen == "manual"


def test_un_anonimo_que_pulsa_inscribirme_va_a_entrar_y_vuelve_al_curso(client, curso_publicado):
    respuesta = inscribirse(client, curso_publicado)
    assert respuesta.status_code == 302
    assert respuesta["Location"] == direccion_entrar(curso_publicado.get_absolute_url())
    assert Inscripcion.objects.count() == 0


def test_un_curso_de_pago_no_se_inscribe_solo(client, alumno, pago):
    respuesta = inscribirse(entrar_como(client, alumno), pago)
    assert respuesta.status_code == 302
    assert Inscripcion.objects.count() == 0


def test_el_aviso_del_curso_de_pago_sale_al_intentar_inscribirse(client, alumno, pago):
    entrar_como(client, alumno)
    html = client.post(reverse("cursos:inscribirse", args=[pago.slug]), follow=True).content.decode()
    assert "Este curso es de pago: no se puede inscribir uno mismo" in html


def test_inscribirse_no_funciona_con_get(client, alumno, curso_publicado):
    respuesta = entrar_como(client, alumno).get(reverse("cursos:inscribirse", args=[curso_publicado.slug]))
    assert respuesta.status_code == 405
    assert Inscripcion.objects.count() == 0


def test_no_se_puede_inscribir_en_un_borrador(client, alumno, curso_con_modulos):
    assert inscribirse(entrar_como(client, alumno), curso_con_modulos).status_code == 404
    assert Inscripcion.objects.count() == 0


def test_no_se_puede_inscribir_en_un_curso_que_no_existe(client, alumno):
    assert entrar_como(client, alumno).post("/cursos/no-existe/inscribirse/").status_code == 404


def test_la_persona_queda_inscrita_solo_ella(client, alumno, otra_persona, curso_publicado):
    inscribirse(entrar_como(client, alumno), curso_publicado)
    assert Inscripcion.objects.filter(alumno=otra_persona).count() == 0


def test_el_formulario_de_inscripcion_no_deja_elegir_a_quien_se_inscribe(client, alumno, otra_persona, curso_publicado):
    # aunque alguien mande un «alumno» a mano, la inscripción es de quien tiene la sesión
    entrar_como(client, alumno).post(reverse("cursos:inscribirse", args=[curso_publicado.slug]), {"alumno": otra_persona.pk, "origen": "pago"})
    inscripcion = Inscripcion.objects.get()
    assert (inscripcion.alumno, inscripcion.origen) == (alumno, "gratis")


# ---------- la página del curso según quién la mira ----------

def pagina_del_curso(client, curso):
    return client.get(curso.get_absolute_url()).content.decode()


def test_un_anonimo_ve_las_lecciones_sin_enlace_y_la_invitacion_a_entrar(client, curso_publicado):
    html = pagina_del_curso(client, curso_publicado)
    una = primera_leccion(curso_publicado)
    assert una.titulo in html
    assert f'href="{una.get_absolute_url()}"' not in html
    assert "inicia sesión" in html
    assert "Inscribirme gratis" not in html
    assert f"{reverse('cuentas:entrar')}?next={curso_publicado.get_absolute_url()}" in html


def test_quien_entro_y_no_esta_inscrito_ve_el_boton_de_inscribirme_gratis(client, alumno, curso_publicado, formulario_de):
    html = pagina_del_curso(entrar_como(client, alumno), curso_publicado)
    formulario = formulario_de(html, reverse("cursos:inscribirse", args=[curso_publicado.slug]))
    assert "Inscribirme gratis" in formulario
    assert "csrfmiddlewaretoken" in formulario  # dentro de ESE formulario (el de «Salir» ya trae uno propio)
    assert f'href="{primera_leccion(curso_publicado).get_absolute_url()}"' not in html


def test_el_inscrito_ve_que_esta_inscrito_y_las_lecciones_son_enlaces(inscrito_en_sesion, curso_publicado):
    html = pagina_del_curso(inscrito_en_sesion, curso_publicado)
    assert "Estás inscrito en este curso." in html
    assert "Inscribirme gratis" not in html
    for una in Leccion.objects.filter(modulo__curso=curso_publicado):
        assert f'href="{una.get_absolute_url()}"' in html


def test_el_dueno_ve_que_no_necesita_inscribirse(admin_client, curso_publicado):
    html = pagina_del_curso(admin_client, curso_publicado)
    assert "como dueño: no necesitas inscribirte" in html
    assert "Inscribirme gratis" not in html
    assert f'href="{primera_leccion(curso_publicado).get_absolute_url()}"' in html


def test_el_instructor_del_curso_ve_que_no_necesita_inscribirse(client, instructor, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    html = pagina_del_curso(entrar_como(client, instructor), curso_publicado)
    assert "como instructor: no necesitas inscribirte" in html


def test_un_curso_de_pago_muestra_el_aviso_y_ningun_boton_de_inscripcion(client, alumno, pago):
    html = pagina_del_curso(entrar_como(client, alumno), pago)
    assert "Este curso es de pago. Para inscribirte, escríbenos" in html
    assert reverse("paginas:contacto") in html
    assert "Inscribirme gratis" not in html
    assert f'href="{primera_leccion(pago).get_absolute_url()}"' not in html


def test_el_aviso_del_curso_de_pago_tambien_se_ve_sin_iniciar_sesion(client, pago):
    assert "Este curso es de pago" in pagina_del_curso(client, pago)


def test_el_inscrito_en_un_curso_de_pago_ve_las_lecciones_y_no_el_aviso(client, alumno, pago):
    Inscripcion.objects.create(alumno=alumno, curso=pago, origen="manual")
    html = pagina_del_curso(entrar_como(client, alumno), pago)
    assert "Este curso es de pago" not in html
    assert f'href="{primera_leccion(pago).get_absolute_url()}"' in html


def test_el_texto_del_aviso_lo_cambia_el_dueno_y_no_se_ejecuta_como_html(client, pago):
    ajustes = AjustesSitio.cargar()
    ajustes.aviso_curso_de_pago = "Paga por QR.\n\n<script>alert(1)</script>"
    ajustes.save()
    html = pagina_del_curso(client, pago)
    assert "<p>Paga por QR.</p>" in html
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


@pytest.mark.panel
def test_el_aviso_se_edita_desde_el_panel_y_se_ve_en_el_sitio(admin_client, client, pago):
    AjustesSitio.cargar()
    datos = {"nombre_sitio": "Cursosia", "lema": "x", "texto_inicio": "y", "aviso_curso_de_pago": "Escríbeme al WhatsApp.", **COLORES}
    assert admin_client.post("/admin/paginas/ajustessitio/1/change/", datos).status_code == 302
    assert "Escríbeme al WhatsApp." in pagina_del_curso(client, pago)


@pytest.mark.panel
def test_la_ficha_de_ajustes_ofrece_el_campo_del_aviso(admin_client):
    AjustesSitio.cargar()
    html = admin_client.get("/admin/paginas/ajustessitio/1/change/").content.decode()
    assert "Cursos de pago" in html
    assert 'name="aviso_curso_de_pago"' in html


def test_los_ajustes_nuevos_traen_un_aviso_por_defecto_que_dice_como_pedir_acceso(db):
    assert "escríbenos desde la página de contacto" in AjustesSitio.cargar().aviso_curso_de_pago


def test_la_pagina_del_curso_gasta_las_mismas_consultas_con_una_leccion_que_con_muchas(client, alumno, curso_publicado):
    entrar_como(client, alumno)
    client.get(curso_publicado.get_absolute_url())  # la primera visita llena cachés y crea la fila de ajustes: no se mide
    with CaptureQueriesContext(connection) as pocas:
        client.get(curso_publicado.get_absolute_url())
    modulo = curso_publicado.modulos.first()
    for numero in range(10):
        Leccion.objects.create(modulo=modulo, titulo=f"Extra {numero}", orden=10 + numero)
    with CaptureQueriesContext(connection) as muchas:
        client.get(curso_publicado.get_absolute_url())
    assert len(muchas) == len(pocas)


# ---------- el panel ----------

@pytest.mark.panel
def test_el_dueno_ve_la_lista_de_inscripciones(admin_client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado, origen="gratis")
    respuesta = admin_client.get("/admin/cursos/inscripcion/")
    assert respuesta.status_code == 200
    html = respuesta.content.decode()
    assert "ana" in html and "Python desde cero" in html and "Gratis (se inscribió sola)" in html


@pytest.mark.panel
def test_el_dueno_inscribe_a_mano_desde_el_panel_y_la_persona_gana_acceso(admin_client, client, alumno, pago):
    una = primera_leccion(pago)
    assert entrar_como(client, alumno).get(una.get_absolute_url()).status_code == 302
    respuesta = admin_client.post("/admin/cursos/inscripcion/add/", {"alumno": alumno.pk, "curso": pago.pk, "origen": "manual"})
    assert respuesta.status_code == 302
    assert Inscripcion.objects.get().origen == "manual"
    assert client.get(una.get_absolute_url()).status_code == 200


@pytest.mark.panel
def test_el_panel_no_deja_inscribir_dos_veces_a_la_misma_persona(admin_client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    respuesta = admin_client.post("/admin/cursos/inscripcion/add/", {"alumno": alumno.pk, "curso": curso_publicado.pk, "origen": "manual"})
    assert respuesta.status_code == 200  # el formulario vuelve con el error
    assert Inscripcion.objects.count() == 1


@pytest.mark.panel
def test_el_dueno_quita_una_inscripcion_desde_el_panel(admin_client, alumno, curso_publicado):
    inscripcion = Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    respuesta = admin_client.post(f"/admin/cursos/inscripcion/{inscripcion.pk}/delete/", {"post": "yes"})
    assert respuesta.status_code == 302
    assert Inscripcion.objects.count() == 0


@pytest.mark.panel
def test_la_lista_de_inscripciones_no_hace_una_consulta_por_fila(admin_client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    admin_client.get("/admin/cursos/inscripcion/")  # la primera visita llena cachés: no se mide
    with CaptureQueriesContext(connection) as una_fila:
        admin_client.get("/admin/cursos/inscripcion/")
    for numero in range(8):
        persona = Usuario.objects.create_user(username=f"p{numero}", password="clave-de-prueba-123")
        Inscripcion.objects.create(alumno=persona, curso=curso_publicado)
    with CaptureQueriesContext(connection) as nueve_filas:
        admin_client.get("/admin/cursos/inscripcion/")
    assert len(nueve_filas) == len(una_fila)


@pytest.mark.panel
def test_un_instructor_no_entra_a_las_inscripciones(client, instructor, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    entrar_como(client, instructor)
    assert client.get("/admin/cursos/inscripcion/").status_code == 403
    assert client.get("/admin/cursos/inscripcion/add/").status_code == 403


@pytest.mark.panel
def test_la_lista_de_cursos_del_panel_cuenta_los_inscritos(admin_client, alumno, otra_persona, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    Inscripcion.objects.create(alumno=otra_persona, curso=curso_publicado)
    Curso.objects.create(titulo="Vacío", slug="vacio", resumen="x")
    html = admin_client.get("/admin/cursos/curso/").content.decode()
    assert 'class="field-inscritos">2<' in html
    assert 'class="field-inscritos">0<' in html


@pytest.mark.panel
def test_el_instructor_ve_los_inscritos_de_sus_cursos_y_no_los_de_otros(client, instructor, alumno, curso_publicado):
    curso_publicado.instructor = instructor
    curso_publicado.save()
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    ajeno = Curso.objects.create(titulo="Ajeno", slug="ajeno", resumen="x")
    Inscripcion.objects.create(alumno=alumno, curso=ajeno)
    html = entrar_como(client, instructor).get("/admin/cursos/curso/").content.decode()
    assert 'class="field-inscritos">1<' in html
    assert "Ajeno" not in html


@pytest.mark.panel
def test_borrar_un_curso_con_inscritos_desde_el_panel_avisa_y_no_lo_borra(admin_client, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    respuesta = admin_client.post(f"/admin/cursos/curso/{curso_publicado.pk}/delete/", {"post": "yes"})
    assert respuesta.status_code == 200  # la página explica que está protegido
    assert Curso.objects.filter(pk=curso_publicado.pk).exists()
