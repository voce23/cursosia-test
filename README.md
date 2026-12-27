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

Para que `pytest` pueda crear su base de prueba, el usuario necesita este permiso (te pide tu clave de `sudo`):
```
sudo -u postgres psql -c "ALTER ROLE cursosia CREATEDB;"     # debe responder: ALTER ROLE
```

## Cómo se ejecuta
```
source .venv/bin/activate
python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"   # copia el resultado a SECRET_KEY en .env
python manage.py migrate        # crea las tablas en PostgreSQL
python manage.py runserver      # abre http://127.0.0.1:8000 en el navegador
python -m pytest                # las pruebas deben pasar
./verificar.sh                  # la rutina completa: git status, check, migraciones y pruebas
```

## El curso, video por video
La carpeta [`curso/`](curso/README.md) reúne el material de cada video desde el video 1: la guía, los comandos y los archivos de práctica. El código del proyecto empieza en el video 12 y cada video de código tiene su etiqueta `video-NN`.

## Estado
- `video-26`: cuentas: registro (`/registro/`), entrar (`/entrar/`), salir (POST) y `/cuenta/` protegida con `login_required`; contraseñas cifradas, correo único y reglas de contraseña de Django; el menú cambia según la sesión; 66 pruebas con pytest.
- `video-25`: formulario de contacto (`/contacto/`) con validación en el servidor, token CSRF y aviso de «gracias»; los mensajes se guardan en `MensajeContacto` (migración `0003`) y se leen en el panel; 48 pruebas con pytest.
- `video-24`: Git como red de seguridad (deshacer con `git restore`, `git revert`, `git reset` y `git reflog`, y `git stash`); regla nueva en `CLAUDE.md`. Sin cambios de código; 35 pruebas con pytest.
- `video-23`: panel de administración: ajustes del sitio editables desde `/admin/` (una sola ficha), títulos en español, botón «Ver en el sitio», grupo «Editores» de ejemplo; migración `0002`; 35 pruebas con pytest.
- `video-22`: primer modelo (`paginas.AjustesSitio`: nombre, lema y texto del inicio) con su migración `0001_initial`; las páginas leen esos textos de la base; 24 pruebas con pytest.
- `video-21`: rutina de verificación (`verificar.sh`) y la prueba `test_no_faltan_migraciones`; 15 pruebas con pytest.
- `video-20`: plantilla base (`templates/base.html`, con `{% extends %}` y `{% block %}`) y archivos estáticos (`static/`, `STATICFILES_DIRS`, `{% static %}`); `STATIC_ROOT` y `collectstatic` listos para publicar. 14 pruebas con pytest.
- `video-19`: app `paginas` con la página de inicio (`/`) y `acerca/`: URLs con nombre (`paginas:inicio`, `paginas:acerca`), vistas con `render` y plantillas. 8 pruebas con pytest.
- `video-18`: proyecto Django 6 (`config/`), app `cuentas` con usuario propio, ajustes desde `.env` (python-decouple), PostgreSQL, `pytest` con 3 pruebas. La app se ve en http://127.0.0.1:8000.
- `video-17`: requisitos y plan por etapas en `docs/PLAN.md`, hecho con plan mode. Sin cambios de código.
- `video-16`: `CLAUDE.md` con la regla del plan mode (cambios grandes: primero el plan, luego aprobar). Sin cambios de código.
- `video-15`: `CLAUDE.md` reescrito como memoria del proyecto (qué es, stack, reglas, decisiones y estado). Sin cambios de código. El video 14 (sesiones, `/clear` y `/compact`) es solo teoría y no deja cambios en el repositorio.
- `video-13`: PostgreSQL 17 activo, usuario y base `cursosia`, `psycopg` instalado, `comprobar_bd.py` y plantilla de `.env` con los datos de la base.
- `video-12`: entorno virtual, dependencias fijadas (`requirements.txt`), `.gitignore` y plantilla de `.env`. Aún no hay proyecto Django (se crea en el video 18).

## Reglas
- Los secretos (`.env`) nunca se suben a Git.
- Antes de cada commit: que el proyecto pase sus pruebas.
