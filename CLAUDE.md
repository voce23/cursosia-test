# Cursosia (LMS en Django 6): memoria del proyecto

- **Qué es:** plataforma de cursos en línea (catálogo, lecciones con video y guía, inscripciones, pagos con comprobante, panel del dueño que administra todo, incluido el contenido de la web).
- **Stack:** Python 3.12 o más (se probó con 3.13), Django 6.0, PostgreSQL (desde el video 13).
- **Entorno:** `python3 -m venv .venv` y `source .venv/bin/activate`; dependencias en `requirements.txt` (versiones fijas).
- **Reglas:**
  - Los secretos van solo en `.env` (nunca en Git). `.env.example` es el molde.
  - Textos para el público en español de Latinoamérica.
  - Antes de dar algo por terminado: ejecutar las pruebas y revisar lo que se cambió.
  - Cada video del curso deja un commit y una etiqueta `video-NN`.
- **Base de datos:** PostgreSQL local (usuario y base `cursosia`); los datos de conexión están en `.env` (nunca en Git). `python comprobar_bd.py` comprueba la conexión.
- **Cómo se ejecuta:** (se completa desde el video 18, cuando exista `manage.py`).
