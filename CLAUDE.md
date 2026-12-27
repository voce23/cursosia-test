# Cursosia (LMS en Django 6): memoria del proyecto

- **Qué es:** plataforma de cursos en línea (catálogo, lecciones con video y guía, inscripciones, pagos con comprobante, panel del dueño que administra todo, incluido el contenido de la web).
- **Stack:** Python 3.12 o más (se probó con 3.13), Django 6.0, PostgreSQL 17 (desde el video 13).
- **Entorno:** `python3 -m venv .venv` y `source .venv/bin/activate`; dependencias en `requirements.txt` (versiones fijas).
- **Base de datos:** PostgreSQL local (usuario y base `cursosia`); los datos de conexión están en `.env` (nunca en Git). `python comprobar_bd.py` comprueba la conexión.
- **Cómo se ejecuta:** con el entorno activo (`source .venv/bin/activate`): `python manage.py migrate`, `python manage.py runserver` (se ve en http://127.0.0.1:8000) y `python -m pytest` para las pruebas.
- **Estructura:** `config/` (ajustes y URLs, leen `.env` con python-decouple), `cuentas/` (usuario propio `cuentas.Usuario`, `AUTH_USER_MODEL`; registro, entrada y salida con sus plantillas en `cuentas/templates/cuentas/`), `paginas/` (páginas del sitio: URLs, vistas, plantillas en `paginas/templates/paginas/`, el modelo `AjustesSitio` —los textos del sitio guardados en la base— su panel en `admin.py`, y el formulario de contacto: `forms.py`, la vista `contacto` y el modelo `MensajeContacto`), `templates/base.html` (plantilla base: todas las páginas la extienden), `static/` (CSS e imágenes de todo el sitio; se usan con `{% load static %}` y `{% static %}`), `tests/` (pytest), `verificar.sh` (la rutina de verificación), `curso/` (material de cada video: guías, comandos y prácticas; no es código del proyecto).
- **Plan:** requisitos y etapas en `docs/PLAN.md` (video 17).

## Reglas
- Los secretos van solo en `.env` (nunca en Git). `.env.example` es el molde: si agregas una variable, agrégala ahí también (sin el valor real).
- Textos para el público en español de Latinoamérica.
- Antes de dar algo por terminado: ejecutar `./verificar.sh` (revisión de Django, migraciones y pruebas), revisar lo que cambió (`git status` y `git diff`) y mostrar la evidencia: el comando y su salida, no solo «listo».
- Cada video del curso deja un commit y una etiqueta `video-NN`.
- Antes de pedirle a Claude un cambio de varios archivos: guardar con `git commit` (el punto de guardado). Si sale mal, volver atrás con Git: `git restore` para lo que no guardaste, `git revert` para un commit. Nunca `git reset --hard` ni `git restore .` sin mirar antes `git status` y `git diff`.
- Cambios que toquen varios archivos o la base de datos: primero en plan mode (Shift+Tab hasta ver «plan mode on»), leer el plan y solo entonces aprobar.
- Todo lo que ve el público se administra desde el panel del dueño, sin tocar código. Cada función nueva se registra en el panel.
- El proyecto es independiente: nada de rutas ni importaciones hacia otros proyectos; su propio `.venv`, su `requirements.txt`, su base y su `.env`.
- Listo para publicar desde el primer día: ajustes por entorno, dependencias fijadas, pruebas.

## Decidido
- Dominio local: `cursosia.test`.
- Cobro por ahora: QR y transferencia, con comprobante.
- Los videos de las lecciones: YouTube público (cursos gratis) o no listado (cursos de pago).

## Estado
- Video 26: cuentas: registro (`/registro/`, con correo único y las reglas de contraseña de Django), entrar (`/entrar/`), salir (POST, `/salir/`) y una página protegida (`/cuenta/`) con `login_required`; la contraseña se guarda cifrada (hash) y el menú cambia según la sesión; sin migraciones nuevas; 66 pruebas. Sigue cursos, módulos y lecciones (video 27).
