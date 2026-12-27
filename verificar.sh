#!/usr/bin/env bash
# Rutina de verificación (video 21): corre las revisiones una por una y se detiene en la primera que falle.
# Uso: con el entorno activo (source .venv/bin/activate), desde la carpeta lms:  ./verificar.sh

paso() { printf '\n== %s\n' "$1"; }
falla() { printf '\nFALLO: %s\n' "$1"; exit 1; }

command -v python > /dev/null || falla "no encuentro python: activa el entorno (source .venv/bin/activate)"
python -c "import django" 2> /dev/null || falla "Django no está instalado en este python: activa el entorno (source .venv/bin/activate)"

paso "1 de 4: qué cambió (git status)"
git status --short

paso "2 de 4: revisión de Django (check)"
python manage.py check || falla "python manage.py check"

paso "3 de 4: ¿falta alguna migración? (makemigrations --check)"
python manage.py makemigrations --check --dry-run || falla "hay cambios en los modelos sin migración: python manage.py makemigrations"

paso "4 de 4: pruebas (pytest)"
python -m pytest -q || falla "python -m pytest"

printf '\nTODO EN ORDEN. Falta lo tuyo: abre el sitio (python manage.py runserver) y míralo con tus ojos.\n'
