"""La base de datos en las pruebas: quién puede tocarla y por qué cada prueba empieza limpia."""
import pytest

from cursos.models import Curso


def test_sin_la_marca_django_db_la_base_no_se_puede_tocar():
    with pytest.raises(RuntimeError, match="Database access not allowed"):
        Curso.objects.count()


@pytest.mark.django_db
def test_primero_una_prueba_crea_un_curso():
    Curso.objects.create(titulo="Solo para esta prueba", slug="solo-para-esta-prueba", resumen="x")
    assert Curso.objects.count() == 1


@pytest.mark.django_db
def test_despues_la_base_esta_vacia_otra_vez():
    # el curso de la prueba anterior ya no existe: cada prueba corre en una transacción que se revierte
    assert Curso.objects.count() == 0


def test_la_fixture_db_tambien_da_acceso(db):
    assert Curso.objects.count() == 0
