# Los archivos que sube el dueño (video 33)

**Qué se sube:** la guía de cada lección, en PDF y en EPUB, desde el panel (módulo → lección → «Guía en PDF» y «Guía en EPUB»).
**Qué NO se sube:** el video. Un video pesa cientos de MB (el del video 31 pesa 310 MB), nginx deja pasar 20 MB por subida y la decisión del video 32 es que el video vive en YouTube (cursos gratis) o en un servicio de video (cursos de pago).

## Dónde viven
- En `MEDIA_ROOT` (`media/` en tu computadora; `/srv/cursosia/media` en el servidor, lo fija `ajustes_servidor.py`). `media/` está en `.gitignore`: los archivos del dueño nunca van a Git.
- Con la forma `guias/<dirección corta del curso>/<título de la lección>-<código de 8 letras>.<pdf|epub>`. El nombre que trae el navegador no se usa (`cursos/archivos.py: ruta_guia`).

## Son privados
- **No hay ninguna ruta pública hacia `media/`:** ni con `DEBUG` encendido (el libro L6 cap. 8 propone `static(settings.MEDIA_URL, ...)` solo para desarrollo; aquí NO se agrega) ni en el servidor (nginx no publica `/media/`).
- Dos pruebas lo vigilan (`tests/test_archivos.py`). Si alguna vez falla, alguien publicó la carpeta.
- La descarga con permiso (solo quien tenga acceso a la lección) llega en el video 34.

## Qué se revisa antes de guardar (`cursos/archivos.py`)
1. La extensión (`FileExtensionValidator`): `.pdf` o `.epub`.
2. El tamaño: máximo 20 MB.
3. El contenido: un PDF empieza con `%PDF-`; un EPUB es un ZIP con un archivo `mimetype` que dice `application/epub+zip`.

La documentación de Django avisa: «No bulletproof technical solution exists at the framework level to safely validate all user uploaded file content.» Estas tres revisiones atajan los errores y los engaños simples, no a un atacante decidido. Por eso solo el dueño sube archivos y por eso son privados.

## Lo que no se probó o no se hizo
- **Un archivo no se borra del disco** cuando se borra la lección o se cambia por otro: Django guarda la ruta, no administra el archivo. Quedan sobrando hasta que se limpien a mano (la copia de los archivos subidos es el video 54).
- La subida real con **nginx** (el límite de 20 MB) se leyó en `sitio.sh`, pero no se probó subiendo un archivo de 20 MB al servidor.
- La documentación de Django 6.0 ya no tiene `DEFAULT_FILE_STORAGE`, que el libro L6 todavía usa; aquí se usa `STORAGES` (video 20).
