#!/usr/bin/env bash
# Rutina de verificación (video 21): corre las revisiones una por una y se detiene en la primera que falle.
# Uso: con el entorno activo (source .venv/bin/activate), desde la carpeta lms:  ./verificar.sh

paso() { printf '\n== %s\n' "$1"; }
falla() { printf '\nFALLO: %s\n' "$1"; exit 1; }

command -v python > /dev/null || falla "no encuentro python: activa el entorno (source .venv/bin/activate)"
python -c "import django" 2> /dev/null || falla "Django no está instalado en este python: activa el entorno (source .venv/bin/activate)"

paso "1 de 5: qué cambió (git status)"
git status --short

paso "2 de 5: revisión de Django (check)"
python manage.py check || falla "python manage.py check"

paso "3 de 5: ¿falta alguna migración? (makemigrations --check)"
python manage.py makemigrations --check --dry-run || falla "hay cambios en los modelos sin migración: python manage.py makemigrations"

paso "4 de 5: secretos (comprobar_secretos.py, etapa 49): ningún secreto en los archivos ni en el historial de Git"
python comprobar_secretos.py || falla "python comprobar_secretos.py (un secreto en los archivos de Git)"
python comprobar_secretos.py --historial || falla "python comprobar_secretos.py --historial (un secreto en el historial de Git)"

paso "5 de 5: pruebas (pytest)"
python -m pytest -q || falla "python -m pytest"

printf '\nTODO EN ORDEN. Falta lo tuyo: abre el sitio (python manage.py runserver) y míralo con tus ojos.\n'
