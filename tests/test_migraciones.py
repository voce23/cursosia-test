import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_no_faltan_migraciones():
    # makemigrations --check termina con error si hay cambios en los modelos sin su migración
    try:
        call_command("makemigrations", "--check", "--dry-run", verbosity=0)
    except SystemExit:
        pytest.fail("Hay cambios en los modelos sin migración: ejecuta python manage.py makemigrations")
