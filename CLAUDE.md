# Cursosia (LMS en Django 6): memoria del proyecto

- **Qué es:** plataforma de cursos en línea (catálogo, lecciones con video y guía, inscripciones, pagos con comprobante, panel del dueño que administra todo, incluido el contenido de la web).
- **Stack:** Python 3.12 o más (se probó con 3.13), Django 6.0, PostgreSQL 17 (desde el video 13).
- **Entorno:** `python3 -m venv .venv` y `source .venv/bin/activate`; dependencias en `requirements.txt` (versiones fijas).
- **Base de datos:** PostgreSQL local (usuario y base `cursosia`); los datos de conexión están en `.env` (nunca en Git). `python comprobar_bd.py` comprueba la conexión.
- **Cómo se ejecuta:** con el entorno activo (`source .venv/bin/activate`): `python manage.py migrate`, `python manage.py runserver` (se ve en http://127.0.0.1:8000) y `python -m pytest` para las pruebas.
- **Estructura:** `config/` (ajustes y URLs, leen `.env` con python-decouple), `cuentas/` (usuario propio `cuentas.Usuario`, `AUTH_USER_MODEL`; registro, entrada y salida con sus plantillas en `cuentas/templates/cuentas/`), `paginas/` (páginas del sitio: URLs, vistas, plantillas en `paginas/templates/paginas/`, el modelo `AjustesSitio` —los textos del sitio guardados en la base— su panel en `admin.py`, y el formulario de contacto: `forms.py`, la vista `contacto` y el modelo `MensajeContacto`), `cursos/` (el contenido: modelos `Curso`, `Modulo` y `Leccion`, su panel en `admin.py`, el catálogo público —`/cursos/` y `/cursos/<dirección corta>/`, solo los publicados— en `views.py` y `urls.py`, y el curso de prueba en `fixtures/curso_demo.json`; se carga con `python manage.py loaddata curso_demo`), `templates/base.html` (plantilla base: todas las páginas la extienden), `static/` (CSS e imágenes de todo el sitio; se usan con `{% load static %}` y `{% static %}`), `tests/` (pytest; `conftest.py` en la raíz trae los datos de prueba compartidos —`curso`, `modulo`, `leccion`, `curso_con_modulos`— y el marcador `panel` agrupa las pruebas del panel), `verificar.sh` (la rutina de verificación), `curso/` (material de cada video: guías, comandos y prácticas; no es código del proyecto).
- **Plan:** requisitos y etapas en `docs/PLAN.md` (video 17).

## Reglas
- Los secretos van solo en `.env` (nunca en Git). `.env.example` es el molde: si agregas una variable, agrégala ahí también (sin el valor real).
- Textos para el público en español de Latinoamérica.
- Antes de dar algo por terminado: ejecutar `./verificar.sh` (revisión de Django, migraciones y pruebas), revisar lo que cambió (`git status` y `git diff`) y mostrar la evidencia: el comando y su salida, no solo «listo».
- Cada video del curso deja un commit y una etiqueta `video-NN`.
- Antes de pedirle a Claude un cambio de varios archivos: guardar con `git commit` (el punto de guardado). Si sale mal, volver atrás con Git: `git restore` para lo que no guardaste, `git revert` para un commit. Nunca `git reset --hard` ni `git restore .` sin mirar antes `git status` y `git diff`.
- Cambios que toquen varios archivos o la base de datos: primero en plan mode (Shift+Tab hasta ver «plan mode on»), leer el plan y solo entonces aprobar.
- Cuando Claude se equivoque: pararlo con `Esc`; mirar qué cambió (`git status` y `git diff`); deshacer (`/rewind` para lo que editó Claude; `git restore .` para los archivos guardados; los archivos nuevos que Git marca con `??` se borran a mano, mirando antes con `git clean -n`); y pedir de nuevo con más detalle (el archivo, qué debe pasar y qué no tocar). Si dos correcciones no arreglan lo mismo, `/clear` y un solo pedido mejor que incluya lo aprendido.
- Las pruebas: cada una prepara, actúa y comprueba una sola cosa; su nombre dice qué pasa («un precio negativo no pasa la validación»); los datos que se repiten van como fixtures en `conftest.py`; los marcadores propios se registran en `pytest.ini` (con `--strict-markers`, uno mal escrito da error).
- Todo lo que ve el público se administra desde el panel del dueño, sin tocar código. Cada función nueva se registra en el panel.
- El proyecto es independiente: nada de rutas ni importaciones hacia otros proyectos; su propio `.venv`, su `requirements.txt`, su base y su `.env`.
- Listo para publicar desde el primer día: ajustes por entorno, dependencias fijadas, pruebas.

## Decidido
- Dominio local: `cursosia.test`.
- Cobro por ahora: QR y transferencia, con comprobante.
- Los videos de las lecciones: YouTube público (cursos gratis) o no listado (cursos de pago).

## Estado
- Video 30: el catálogo de cursos: `/cursos/` (solo los publicados, por título, con «Gratis» o el precio y el número de módulos) y `/cursos/<dirección corta>/` (módulos y lecciones en orden); un borrador, o una dirección que no existe, da 404 (ni el dueño ve un borrador en el sitio: para revisarlo está el panel); `Curso.get_absolute_url` (botón «Ver en el sitio» del panel); el menú y el inicio llevan al catálogo; sin migraciones; 115 pruebas. Sigue la página de una lección (video 31).
