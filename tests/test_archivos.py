import importlib
import io
import zipfile

import pytest
from django.conf import settings as ajustes
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import clear_url_caches

from cursos import archivos
from cursos.models import Leccion

PDF = b"%PDF-1.4\n1 0 obj\n<< >>\nendobj\ntrailer\n<< >>\n%%EOF\n"


def hacer_epub(con_mimetype=True):
    """Un EPUB mínimo en memoria: un ZIP cuyo archivo «mimetype» dice application/epub+zip."""
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w") as zip_epub:
        if con_mimetype:
            zip_epub.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        zip_epub.writestr("capitulo.xhtml", "<html><body>Hola</body></html>")
    return memoria.getvalue()


def subir(nombre, contenido):
    return SimpleUploadedFile(nombre, contenido)


# --- el nombre con que se guarda ---


def test_la_ruta_usa_el_curso_y_el_titulo_no_el_nombre_que_trae_el_navegador(leccion):
    ruta = archivos.ruta_guia(leccion, "mi tarea final (3).PDF")
    assert ruta.startswith("guias/python-desde-cero/bienvenida-")
    assert ruta.endswith(".pdf")
    assert "tarea" not in ruta


def test_un_nombre_con_rutas_raras_no_sale_de_la_carpeta_de_guias(leccion):
    ruta = archivos.ruta_guia(leccion, "../../../etc/passwd.pdf")
    assert ".." not in ruta
    assert ruta.startswith("guias/python-desde-cero/")


def test_una_extension_que_no_es_pdf_ni_epub_no_se_conserva(leccion):
    assert "." not in archivos.ruta_guia(leccion, "programa.exe").rsplit("/", 1)[1]


def test_dos_guias_con_el_mismo_nombre_no_se_pisan(leccion):
    assert archivos.ruta_guia(leccion, "a.pdf") != archivos.ruta_guia(leccion, "a.pdf")


# --- la revisión del contenido ---


def test_un_pdf_de_verdad_pasa_la_revision():
    archivos.validar_pdf(subir("guia.pdf", PDF))


def test_un_archivo_con_nombre_pdf_pero_otro_contenido_no_pasa():
    with pytest.raises(ValidationError) as error:
        archivos.validar_pdf(subir("guia.pdf", b"MZ\x90\x00 esto es un programa"))
    assert error.value.code == "no_es_pdf"


def test_un_epub_de_verdad_pasa_la_revision():
    archivos.validar_epub(subir("guia.epub", hacer_epub()))


def test_un_zip_sin_mimetype_no_es_un_epub():
    with pytest.raises(ValidationError) as error:
        archivos.validar_epub(subir("guia.epub", hacer_epub(con_mimetype=False)))
    assert error.value.code == "no_es_epub"


def test_un_texto_con_nombre_epub_no_es_un_epub():
    with pytest.raises(ValidationError):
        archivos.validar_epub(subir("guia.epub", b"hola, no soy un zip"))


def test_la_revision_deja_el_archivo_listo_para_guardarse():
    archivo = subir("guia.epub", hacer_epub())
    archivos.validar_epub(archivo)
    assert archivo.tell() == 0


def test_un_archivo_mas_grande_que_el_maximo_no_pasa(monkeypatch):
    monkeypatch.setattr(archivos, "TAMANO_MAXIMO", 10)
    with pytest.raises(ValidationError) as error:
        archivos.validar_tamano(subir("guia.pdf", PDF))
    assert error.value.code == "muy_grande"


def test_el_maximo_es_el_mismo_que_pone_nginx_en_el_servidor():
    assert archivos.TAMANO_MAXIMO_MB == 20


# --- guardar de verdad (modelo y carpeta) ---


def test_la_guia_se_guarda_en_media_y_la_leccion_recuerda_su_ruta(leccion, settings):
    leccion.guia_pdf = subir("guia.pdf", PDF)
    leccion.full_clean()
    leccion.save()
    leccion.refresh_from_db()
    assert leccion.guia_pdf.name.startswith("guias/python-desde-cero/bienvenida-")
    assert (settings.MEDIA_ROOT / leccion.guia_pdf.name).read_bytes() == PDF


def test_el_modelo_rechaza_un_pdf_falso(leccion):
    leccion.guia_pdf = subir("guia.pdf", b"no soy un pdf")
    with pytest.raises(ValidationError) as error:
        leccion.full_clean()
    assert "guia_pdf" in error.value.message_dict


def test_el_modelo_rechaza_una_extension_equivocada(leccion):
    leccion.guia_pdf = subir("guia.epub", PDF)
    with pytest.raises(ValidationError) as error:
        leccion.full_clean()
    assert "guia_pdf" in error.value.message_dict


def test_una_guia_ya_guardada_no_se_vuelve_a_revisar_al_validar(leccion, settings):
    leccion.guia_pdf = subir("guia.pdf", PDF)
    leccion.save()
    (settings.MEDIA_ROOT / leccion.guia_pdf.name).unlink()  # el archivo desapareció del disco
    leccion.refresh_from_db()
    leccion.full_clean()  # no debe fallar: no hay nada nuevo que revisar


def test_una_leccion_sin_guias_sigue_siendo_valida(leccion):
    leccion.full_clean()
    assert not leccion.guia_pdf
    assert not leccion.guia_epub


# --- los archivos son privados ---


def test_un_archivo_guardado_no_se_puede_pedir_por_media(leccion, client):
    leccion.guia_pdf = subir("guia.pdf", PDF)
    leccion.save()
    assert client.get(ajustes.MEDIA_URL + leccion.guia_pdf.name).status_code == 404


def test_ni_con_debug_encendido_se_publica_la_carpeta_de_archivos(leccion, client, settings):
    """Con DEBUG encendido es donde alguien pondría la ruta de /media/ del libro; aquí se vuelve a cargar config/urls.py así."""
    import config.urls

    leccion.guia_pdf = subir("guia.pdf", PDF)
    leccion.save()
    settings.DEBUG = True
    importlib.reload(config.urls)
    clear_url_caches()
    try:
        assert client.get(ajustes.MEDIA_URL + leccion.guia_pdf.name).status_code == 404
    finally:
        settings.DEBUG = False
        importlib.reload(config.urls)
        clear_url_caches()


def test_la_carpeta_de_archivos_no_es_la_de_los_estaticos(settings):
    assert settings.MEDIA_ROOT != settings.STATIC_ROOT
    assert settings.MEDIA_URL != settings.STATIC_URL
    assert settings.MEDIA_URL.endswith("/")


# --- desde el panel ---


@pytest.mark.panel
class TestSubirDesdeElPanel:
    def datos(self, leccion, **archivos_subidos):
        """Lo mismo que el navegador envía al guardar el módulo: sus campos y los de su lección."""
        modulo = leccion.modulo
        datos = {
            "curso": modulo.curso_id, "titulo": modulo.titulo, "orden": modulo.orden,
            "lecciones-TOTAL_FORMS": 1, "lecciones-INITIAL_FORMS": 1, "lecciones-MIN_NUM_FORMS": 0, "lecciones-MAX_NUM_FORMS": 1000,
            "lecciones-0-id": leccion.pk, "lecciones-0-modulo": modulo.pk,
            "lecciones-0-titulo": leccion.titulo, "lecciones-0-orden": leccion.orden, "lecciones-0-minutos": leccion.minutos,
        }
        datos.update({f"lecciones-0-{campo}": archivo for campo, archivo in archivos_subidos.items()})
        return datos

    def url(self, leccion):
        return f"/admin/cursos/modulo/{leccion.modulo_id}/change/"

    def test_la_ficha_ofrece_subir_la_guia(self, admin_client, leccion):
        html = admin_client.get(self.url(leccion)).content.decode()
        assert 'enctype="multipart/form-data"' in html
        assert 'type="file"' in html
        assert "Guía en PDF" in html
        assert "Guía en EPUB" in html

    def test_el_dueno_sube_un_pdf_y_un_epub(self, admin_client, leccion, settings):
        datos = self.datos(leccion, guia_pdf=subir("guia.pdf", PDF), guia_epub=subir("guia.epub", hacer_epub()))
        respuesta = admin_client.post(self.url(leccion), datos)
        assert respuesta.status_code == 302
        leccion.refresh_from_db()
        assert (settings.MEDIA_ROOT / leccion.guia_pdf.name).read_bytes() == PDF
        assert (settings.MEDIA_ROOT / leccion.guia_epub.name).exists()

    def test_un_pdf_falso_se_rechaza_con_un_aviso_y_no_se_guarda(self, admin_client, leccion, settings):
        respuesta = admin_client.post(self.url(leccion), self.datos(leccion, guia_pdf=subir("guia.pdf", b"no soy un pdf")))
        assert respuesta.status_code == 200
        assert "no es un PDF" in respuesta.content.decode()
        leccion.refresh_from_db()
        assert not leccion.guia_pdf
        assert not (settings.MEDIA_ROOT / "guias").exists()

    def test_guardar_el_modulo_sin_tocar_la_guia_no_la_cambia(self, admin_client, leccion):
        admin_client.post(self.url(leccion), self.datos(leccion, guia_pdf=subir("guia.pdf", PDF)))
        leccion.refresh_from_db()
        nombre = leccion.guia_pdf.name
        respuesta = admin_client.post(self.url(leccion), self.datos(leccion))
        assert respuesta.status_code == 302
        leccion.refresh_from_db()
        assert leccion.guia_pdf.name == nombre
        assert Leccion.objects.count() == 1

    def test_el_panel_muestra_el_nombre_de_la_guia_guardada_pero_sin_enlace_a_media(self, admin_client, leccion):
        admin_client.post(self.url(leccion), self.datos(leccion, guia_pdf=subir("guia.pdf", PDF)))
        leccion.refresh_from_db()
        html = admin_client.get(self.url(leccion)).content.decode()
        assert leccion.guia_pdf.name in html
        assert f'href="{ajustes.MEDIA_URL}' not in html
        assert "(privado)" in html
