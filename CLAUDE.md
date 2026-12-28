# Cursosia (LMS en Django 6): memoria del proyecto

- **Qué es:** plataforma de cursos en línea (catálogo, lecciones con video y guía, inscripciones, pagos con comprobante, panel del dueño que administra todo, incluido el contenido de la web).
- **Stack:** Python 3.12 o más (se probó con 3.13), Django 6.0, PostgreSQL 17 (desde el video 13).
- **Entorno:** `python3 -m venv .venv` y `source .venv/bin/activate`; dependencias en `requirements.txt` (versiones fijas).
- **Base de datos:** PostgreSQL local (usuario y base `cursosia`); los datos de conexión están en `.env` (nunca en Git). `python comprobar_bd.py` comprueba la conexión.
- **Cómo se ejecuta:** con el entorno activo (`source .venv/bin/activate`): `python manage.py migrate`, `python manage.py runserver` (se ve en http://127.0.0.1:8000) y `python -m pytest` para las pruebas.
- **Estructura:** `config/` (ajustes y URLs, leen `.env` con python-decouple; `almacenamiento.py` publica los estáticos con una huella en el nombre, para que el navegador nunca muestre un CSS viejo), `cuentas/` (usuario propio `cuentas.Usuario`, `AUTH_USER_MODEL`; registro, entrada y salida con sus plantillas en `cuentas/templates/cuentas/`), `paginas/` (páginas del sitio: URLs, vistas, plantillas en `paginas/templates/paginas/`, el modelo `AjustesSitio` —los textos del sitio guardados en la base— su panel en `admin.py`, y el formulario de contacto: `forms.py`, la vista `contacto` y el modelo `MensajeContacto`), `cursos/` (el contenido: modelos `Curso`, `Modulo` y `Leccion`, su panel en `admin.py`, el catálogo público —`/cursos/`, `/cursos/<dirección corta>/` y la página de cada lección `/cursos/<dirección corta>/leccion/<número>/`, solo los publicados— en `views.py` y `urls.py`, `videos.py` (reconoce el video de YouTube dentro de un enlace), y el curso de prueba en `fixtures/curso_demo.json`; se carga con `python manage.py loaddata curso_demo`), `templates/base.html` (plantilla base: todas las páginas la extienden), `static/` (CSS e imágenes de todo el sitio; se usan con `{% load static %}` y `{% static %}`), `tests/` (pytest; `conftest.py` en la raíz trae los datos de prueba compartidos —`curso`, `modulo`, `leccion`, `curso_con_modulos`— el marcador `panel` agrupa las pruebas del panel y la fixture automática `estaticos_sin_publicar` hace que las pruebas no dependan de si corriste `collectstatic`), `verificar.sh` (la rutina de verificación), `curso/` (material de cada video: guías, comandos y prácticas; no es código del proyecto).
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
- Video 31: la página de una lección: `/cursos/<dirección corta>/leccion/<número>/` con su video de YouTube incrustado de forma segura (solo si el enlace es de YouTube; `youtube-nocookie.com`, `title`, `loading="lazy"` y `referrerpolicy` por defecto), su texto en párrafos, «Lección N de M», anterior y siguiente (también entre módulos); un enlace de otro servicio se ofrece como enlace, sin video se avisa; un curso borrador, una lección inexistente o de otro curso dan 404; la página del curso enlaza a cada lección; 3 consultas por lección; sin migraciones; 157 pruebas. Corrección aparte (sin etiqueta): estáticos con huella (`config/almacenamiento.py`). Todavía no hay bloqueo por inscripción ni por pago: llega en los videos 39 y 40. Sigue dónde guardar los videos (video 32).
