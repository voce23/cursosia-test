"""Datos de prueba compartidos: pytest encuentra este archivo solo y ofrece estas fixtures a todos los archivos de tests/."""
import pytest
from django.contrib.auth import get_user_model

from cursos.models import Curso, Inscripcion, Leccion, Modulo


@pytest.fixture
def curso(db):
    """Un curso nuevo: borrador y gratis. Pide `db` porque guarda en la base."""
    return Curso.objects.create(titulo="Python desde cero", slug="python-desde-cero", resumen="Para empezar")


@pytest.fixture
def modulo(curso):
    return Modulo.objects.create(curso=curso, titulo="Primeros pasos", orden=1)


@pytest.fixture
def leccion(modulo):
    return Leccion.objects.create(modulo=modulo, titulo="Bienvenida", orden=1, minutos=3)


@pytest.fixture
def curso_con_modulos(curso):
    """El mismo curso, con dos módulos y dos lecciones en cada uno."""
    for orden, titulo in ((1, "Primeros pasos"), (2, "Tu primera página")):
        modulo = Modulo.objects.create(curso=curso, titulo=titulo, orden=orden)
        for numero in (1, 2):
            Leccion.objects.create(modulo=modulo, titulo=f"{titulo}: lección {numero}", orden=numero)
    return curso


@pytest.fixture
def curso_publicado(curso_con_modulos):
    """El curso con módulos, ya publicado: el único que el público puede ver."""
    curso_con_modulos.publicado = True
    curso_con_modulos.save()
    return curso_con_modulos


@pytest.fixture
def alumno(db):
    """Una persona con cuenta, sin permisos especiales."""
    return get_user_model().objects.create_user(username="ana", password="clave-de-prueba-123")


@pytest.fixture
def alumno_en_sesion(client, alumno):
    """El cliente de pruebas con `alumno` ya dentro (como si hubiera iniciado sesión)."""
    client.force_login(alumno)
    return client


@pytest.fixture
def inscrito_en_sesion(client, alumno, curso_publicado):
    """El cliente con `alumno` dentro Y ya inscrito en `curso_publicado`: el que puede ver sus lecciones y bajar sus guías."""
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado, origen="manual")
    client.force_login(alumno)
    return client


@pytest.fixture(autouse=True)
def estaticos_sin_publicar(settings, tmp_path):
    """Las pruebas no dependen de si corriste `collectstatic` en tu computadora: aquí la carpeta de publicados está vacía."""
    settings.STATIC_ROOT = tmp_path / "staticfiles"


@pytest.fixture(autouse=True)
def archivos_en_carpeta_temporal(settings, tmp_path):
    """Los archivos que suben las pruebas van a una carpeta temporal: nunca ensucian la carpeta media/ de verdad."""
    settings.MEDIA_ROOT = tmp_path / "media"
