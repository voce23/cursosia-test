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

## Estado
- `video-12`: entorno virtual, dependencias fijadas (`requirements.txt`), `.gitignore` y plantilla de `.env`. Aún no hay proyecto Django (se crea en el video 18).

## Reglas
- Los secretos (`.env`) nunca se suben a Git.
- Antes de cada commit: que el proyecto pase sus pruebas.
