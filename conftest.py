"""Datos de prueba compartidos: pytest encuentra este archivo solo y ofrece estas fixtures a todos los archivos de tests/."""
import pytest
from django.contrib.auth import get_user_model

from cursos.models import Curso, Inscripcion, Leccion, Modulo, Pedido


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


@pytest.fixture
def curso_de_pago(curso_publicado):
    """El curso publicado, pero de pago (49)."""
    curso_publicado.precio = 49
    curso_publicado.save()
    return curso_publicado


@pytest.fixture
def pedido(alumno, curso_de_pago):
    """Un pedido recién creado (esperando el comprobante) de `alumno` por `curso_de_pago`."""
    return Pedido.objects.create(alumno=alumno, curso=curso_de_pago, monto=curso_de_pago.precio, moneda="Bs")


@pytest.fixture
def subida_png():
    """Devuelve una función que arma un archivo PNG de verdad, listo para subir (como lo manda el navegador)."""
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from PIL import Image

    def armar(nombre="comprobante.png", ancho=40, alto=30, formato="PNG"):
        buffer = io.BytesIO()
        Image.new("RGB", (ancho, alto), "#3366cc").save(buffer, format=formato)
        return SimpleUploadedFile(nombre, buffer.getvalue())

    return armar


@pytest.fixture
def subida_pdf():
    """Devuelve una función que arma un PDF mínimo (empieza como un PDF; con eso basta para la revisión de contenido)."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    def armar(nombre="comprobante.pdf", relleno=0):
        return SimpleUploadedFile(nombre, b"%PDF-1.4\n" + b"0" * relleno)

    return armar


@pytest.fixture
def formulario_de():
    """Devuelve una función que saca de un HTML el formulario que apunta a una dirección.

    Para comprobar lo que lleva ADENTRO de ese formulario: «el token CSRF está en la página» no basta, porque el botón «Salir» de
    todas las páginas con sesión iniciada ya trae uno.
    """
    import re

    def buscar(html, accion):
        formularios = re.findall(r"<form\b[^>]*>.*?</form>", html, flags=re.S)
        elegidos = [f for f in formularios if f'action="{accion}"' in f]
        assert len(elegidos) == 1, f"debe haber un formulario hacia {accion}; hay {len(elegidos)}"
        return elegidos[0]

    return buscar


@pytest.fixture(autouse=True)
def estaticos_sin_publicar(settings, tmp_path):
    """Las pruebas no dependen de si corriste `collectstatic` en tu computadora: aquí la carpeta de publicados está vacía."""
    settings.STATIC_ROOT = tmp_path / "staticfiles"


@pytest.fixture(autouse=True)
def archivos_en_carpeta_temporal(settings, tmp_path):
    """Los archivos que suben las pruebas van a una carpeta temporal: nunca ensucian la carpeta media/ de verdad."""
    settings.MEDIA_ROOT = tmp_path / "media"
