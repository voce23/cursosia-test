"""La descarga protegida de las guías: la única puerta hacia media/ (que no se publica)."""
import io
import zipfile

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

PDF = b"%PDF-1.4\n1 0 obj\n<< >>\nendobj\ntrailer\n<< >>\n%%EOF\n"


def hacer_epub():
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as zip_epub:
        zip_epub.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zip_epub.writestr("capitulo.xhtml", "<html><body>Hola</body></html>")
    return memoria.getvalue()


EPUB = hacer_epub()


@pytest.fixture
def leccion_con_guias(curso_publicado):
    """La primera lección del curso publicado, con su guía en PDF y en EPUB ya subidas."""
    una = curso_publicado.modulos.first().lecciones.first()
    una.titulo = "Bienvenida"
    una.guia_pdf = SimpleUploadedFile("lo-que-sea.pdf", PDF)
    una.guia_epub = SimpleUploadedFile("lo-que-sea.epub", EPUB)
    una.save()
    return una


def direccion(leccion, formato):
    return reverse("cursos:guia", args=[leccion.modulo.curso.slug, leccion.pk, formato])


def contenido(respuesta):
    return b"".join(respuesta.streaming_content)


# --- quién puede descargar ---


def test_un_anonimo_es_enviado_a_entrar_y_no_recibe_el_archivo(client, leccion_con_guias):
    respuesta = client.get(direccion(leccion_con_guias, "pdf"))
    assert respuesta.status_code == 302
    assert respuesta["Location"] == f"{reverse('cuentas:entrar')}?next={direccion(leccion_con_guias, 'pdf')}"
    assert not respuesta.has_header("Content-Disposition")


def test_con_sesion_recibe_el_pdf_idéntico_byte_a_byte(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "pdf"))
    assert respuesta.status_code == 200
    assert contenido(respuesta) == PDF


def test_con_sesion_recibe_el_epub_idéntico_byte_a_byte(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "epub"))
    assert respuesta.status_code == 200
    assert contenido(respuesta) == EPUB


# --- cómo sale la respuesta ---


def test_el_pdf_sale_como_descarga_con_un_nombre_limpio_y_su_tipo(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "pdf"))
    assert respuesta["Content-Type"] == "application/pdf"
    assert respuesta["Content-Disposition"] == 'attachment; filename="guia-bienvenida.pdf"'


def test_el_epub_sale_como_descarga_con_su_tipo(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "epub"))
    assert respuesta["Content-Type"] == "application/epub+zip"
    assert respuesta["Content-Disposition"] == 'attachment; filename="guia-bienvenida.epub"'


def test_el_nombre_de_la_descarga_no_deja_ver_la_ruta_ni_el_nombre_que_trajo_el_navegador(alumno_en_sesion, leccion_con_guias):
    cabeceras = str(alumno_en_sesion.get(direccion(leccion_con_guias, "pdf")).headers)
    assert "guias/" not in cabeceras
    assert "lo-que-sea" not in cabeceras


def test_la_descarga_pide_que_no_se_guarde_en_cachés_compartidas_ni_se_adivine_el_tipo(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "pdf"))
    assert "private" in respuesta["Cache-Control"]
    assert respuesta["X-Content-Type-Options"] == "nosniff"


# --- lo que da 404 ---


def test_un_formato_desconocido_da_404(alumno_en_sesion, leccion_con_guias):
    assert alumno_en_sesion.get(direccion(leccion_con_guias, "docx")).status_code == 404


def test_la_guía_de_un_curso_borrador_da_404(alumno_en_sesion, leccion_con_guias):
    curso = leccion_con_guias.modulo.curso
    curso.publicado = False
    curso.save()
    assert alumno_en_sesion.get(direccion(leccion_con_guias, "pdf")).status_code == 404


def test_una_lección_de_otro_curso_da_404(alumno_en_sesion, leccion_con_guias):
    from cursos.models import Curso

    Curso.objects.create(titulo="Otro curso", slug="otro-curso", publicado=True)
    direccion_cruzada = reverse("cursos:guia", args=["otro-curso", leccion_con_guias.pk, "pdf"])
    assert alumno_en_sesion.get(direccion_cruzada).status_code == 404


def test_una_lección_sin_guía_da_404(alumno_en_sesion, leccion_con_guias):
    leccion_con_guias.guia_epub = ""
    leccion_con_guias.save()
    assert alumno_en_sesion.get(direccion(leccion_con_guias, "epub")).status_code == 404


def test_si_el_archivo_ya_no_está_en_el_disco_da_404_y_no_un_error(alumno_en_sesion, leccion_con_guias):
    import os

    os.remove(leccion_con_guias.guia_pdf.path)
    assert alumno_en_sesion.get(direccion(leccion_con_guias, "pdf")).status_code == 404


# --- la página de la lección ---


def test_sin_sesión_la_lección_invita_a_entrar_y_no_muestra_el_enlace_de_descarga(client, leccion_con_guias):
    html = client.get(leccion_con_guias.get_absolute_url()).content.decode()
    assert "inicia sesión" in html
    assert "/guia/pdf/" not in html


def test_con_sesión_la_lección_muestra_los_dos_botones_de_descarga(alumno_en_sesion, leccion_con_guias):
    html = alumno_en_sesion.get(leccion_con_guias.get_absolute_url()).content.decode()
    assert "Descargar la guía (PDF)" in html
    assert "Descargar la guía (EPUB)" in html


def test_el_botón_de_la_página_lleva_a_una_descarga_que_funciona(alumno_en_sesion, leccion_con_guias):
    respuesta = alumno_en_sesion.get(direccion(leccion_con_guias, "pdf"))
    assert contenido(respuesta) == PDF
    assert direccion(leccion_con_guias, "pdf") in alumno_en_sesion.get(leccion_con_guias.get_absolute_url()).content.decode()


def test_una_lección_sin_guías_no_muestra_la_sección_de_guías(alumno_en_sesion, curso_publicado):
    una = curso_publicado.modulos.first().lecciones.first()
    html = alumno_en_sesion.get(una.get_absolute_url()).content.decode()
    assert "Guía de la lección" not in html


def test_solo_se_ofrece_el_formato_que_existe(alumno_en_sesion, leccion_con_guias):
    leccion_con_guias.guia_epub = ""
    leccion_con_guias.save()
    html = alumno_en_sesion.get(leccion_con_guias.get_absolute_url()).content.decode()
    assert "Descargar la guía (PDF)" in html
    assert "Descargar la guía (EPUB)" not in html
