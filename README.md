# Cursosia: plataforma de cursos en línea (Django 6)

Proyecto del curso «Creando una plataforma de cursos online con Django 6». Se construye paso a paso, un video a la vez; cada video tiene su etiqueta de Git (`video-NN`).

## Cómo prepararlo en tu computadora
```
git clone <la dirección de este repositorio> lms
cd lms
python3 -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m django --version        # debe decir 6.0.x
```

## Base de datos (PostgreSQL)
```
sudo systemctl start postgresql
sudo -u postgres createuser --pwprompt cursosia     # te pide la contraseña de la base
sudo -u postgres createdb --owner=cursosia cursosia
cp .env.example .env                                  # y pon tu contraseña en .env
python comprobar_bd.py                                # debe mostrar tu usuario, la base y la versión
```

## Estado
- `video-17`: requisitos y plan por etapas en `docs/PLAN.md`, hecho con plan mode. Sin cambios de código.
- `video-16`: `CLAUDE.md` con la regla del plan mode (cambios grandes: primero el plan, luego aprobar). Sin cambios de código.
- `video-15`: `CLAUDE.md` reescrito como memoria del proyecto (qué es, stack, reglas, decisiones y estado). Sin cambios de código. El video 14 (sesiones, `/clear` y `/compact`) es solo teoría y no deja cambios en el repositorio.
- `video-13`: PostgreSQL 17 activo, usuario y base `cursosia`, `psycopg` instalado, `comprobar_bd.py` y plantilla de `.env` con los datos de la base.
- `video-12`: entorno virtual, dependencias fijadas (`requirements.txt`), `.gitignore` y plantilla de `.env`. Aún no hay proyecto Django (se crea en el video 18).

## Reglas
- Los secretos (`.env`) nunca se suben a Git.
- Antes de cada commit: que el proyecto pase sus pruebas.
