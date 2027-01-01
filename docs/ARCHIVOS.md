# Los archivos que sube el dueño (video 33)

**Qué se sube:** la guía de cada lección, en PDF y en EPUB, desde el panel (módulo → lección → «Guía en PDF» y «Guía en EPUB»).
**Qué NO se sube:** el video. Un video pesa cientos de MB (el del video 31 pesa 310 MB), nginx deja pasar 25 MB por subida (20 MB de archivo más el resto del formulario) y la decisión del video 32 es que el video vive en YouTube (cursos gratis) o en un servicio de video (cursos de pago).

## Dónde viven
- En `MEDIA_ROOT` (`media/` en tu computadora; `/srv/cursosia/media` en el servidor, lo fija `ajustes_servidor.py`). `media/` está en `.gitignore`: los archivos del dueño nunca van a Git.
- Con la forma `guias/<dirección corta del curso>/<título de la lección>-<código de 8 letras>.<pdf|epub>`. El nombre que trae el navegador no se usa (`cursos/archivos.py: ruta_guia`).

## Son privados
- **Excepción (etapa 38): el logo del sitio** es público, pero solo por la vista `/logo/`; no se publica ninguna carpeta (`docs/APARIENCIA.md`).
- **No hay ninguna ruta pública hacia `media/`:** ni con `DEBUG` encendido (el libro L6 cap. 8 propone `static(settings.MEDIA_URL, ...)` solo para desarrollo; aquí NO se agrega) ni en el servidor (nginx no publica `/media/`).
- Dos pruebas lo vigilan (`tests/test_archivos.py`). Si alguna vez falla, alguien publicó la carpeta.
- La única puerta hacia estos archivos es la descarga con permiso (siguiente sección).

## Cómo se descargan (etapa 34)
- Dos direcciones por lección: `/cursos/<curso>/leccion/<n>/guia/pdf/` y `.../guia/epub/` (`cursos/views.py: descargar_guia`).
- **Hoy puede descargar cualquiera con sesión iniciada.** Un anónimo va a `/entrar/?next=…` y, al entrar, vuelve a donde estaba. Cuando lleguen la inscripción y el pago (etapas 39–40), se endurece: inscrito en el curso, o con el pago aprobado si el curso es de pago.
- 404 si el formato no existe, el curso es borrador, la lección es de otro curso, la lección no tiene ese archivo o el archivo ya no está en el disco. Nunca se arma una ruta con lo que llega en la dirección: el archivo se abre por el campo de la lección.
- Sale con `FileResponse` (por trozos): `Content-Disposition: attachment` con un nombre limpio (`guia-<título>.pdf`), el tipo correcto, `Cache-Control: private` y `X-Content-Type-Options: nosniff` (lo pone Django).
- En la página de la lección: botones «Descargar la guía» solo de los formatos que existen; al anónimo se le invita a iniciar sesión.

## Qué se revisa antes de guardar (`cursos/archivos.py`)
1. La extensión (`FileExtensionValidator`): `.pdf` o `.epub`.
2. El tamaño: máximo 20 MB.
3. El contenido: un PDF empieza con `%PDF-`; un EPUB es un ZIP con un archivo `mimetype` que dice `application/epub+zip`.

La documentación de Django avisa: «No bulletproof technical solution exists at the framework level to safely validate all user uploaded file content.» Estas tres revisiones atajan los errores y los engaños simples, no a un atacante decidido. Por eso solo el dueño sube archivos y por eso son privados.

## Lo que no se probó o no se hizo
- **Un archivo no se borra del disco** cuando se borra la lección o se cambia por otro: Django guarda la ruta, no administra el archivo. Quedan sobrando hasta que se limpien a mano (la copia de los archivos subidos es el video 54).
- **La subida y la descarga reales con gunicorn y nginx se probaron en el ensayo de la etapa 44** (`docs/ENSAYO.md`): una guía de 19 MB sube y se descarga idéntica byte a byte. El ensayo encontró que con `client_max_body_size 20m` una guía válida de casi 20 MB recibía el 413 de nginx y nunca se veía el aviso de la aplicación; la plantilla de nginx pasó a `25m` (**pendiente de aplicar en el servidor**, con tu `sudo`).
- La documentación de Django 6.0 ya no tiene `DEFAULT_FILE_STORAGE`, que el libro L6 todavía usa; aquí se usa `STORAGES` (video 20).


## La portada de un curso (etapa 59) — lo ÚNICO de los cursos que se publica
- **Dónde:** `Curso.imagen`, en `media/portadas/curso-<código>.<extensión>` (el nombre del navegador no se usa; el código cambia con cada imagen nueva). Se sube en el panel, *Cursos → Portada*; el instructor la cambia en SUS cursos.
- **Qué se revisa** (`cursos/portadas.py`, que reutiliza `revisar_imagen` de `paginas/apariencia.py`): PNG, JPG o WebP (ni SVG ni GIF), hasta 2 MB y 3000 × 3000 px, y la extensión debe coincidir con lo que la imagen es por dentro.
- **Cómo se publica:** `media/` sigue sin ninguna ruta (una prueba lo vigila). La portada sale **solo** por `/cursos/<dirección corta>/portada/`, ya reducida: WebP de **960 × 540** (16:9, recortada al centro con `ImageOps.fit`, la foto de celular girada se endereza con `exif_transpose` y la transparencia se rellena de blanco). Queda en memoria (`lru_cache`, 64 portadas). Una portada de 3000 px y 2 MB viaja como ~30–60 KB.
- **Quién la ve:** solo la de un curso **publicado**; de un borrador, de uno sin portada o con el archivo borrado, 404 (también para el dueño). Caché de **un día** (no una semana como el logo): si el curso vuelve a borrador, su imagen no debe seguir saliendo de una caché intermedia (Cloudflare) por mucho tiempo.
- **Sin portada:** la tarjeta dibuja un bloque con las iniciales del título y un degradado de la marca; no se pide ninguna imagen.
- **Al compartir** la página de un curso con portada en redes, sale su imagen grande (`og:image` + `twitter:card=summary_large_image`); sin ella, el logo del sitio.
- **Sin probar:** qué hace Cloudflare con la caché de un día de una imagen de un curso que pasó a borrador (se supone que la respeta; habría que vaciarla a mano desde su panel si importara el minuto exacto).
