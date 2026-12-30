# Seguridad de Cursosia: qué está puesto, qué se aceptó y qué falta (etapa 49)

Los secretos (dónde viven, cómo se cambian, qué hacer si se filtra) están en `docs/SECRETOS.md`. Aquí: los ajustes de producción.

## Lo que ahora trae `config/settings.py` por sí solo
Antes, estas protecciones vivían **solo** en `ajustes_servidor.py` (un archivo del servidor, fuera de este repositorio): el proyecto suelto salía inseguro. Ahora el proyecto las trae, **controladas por el entorno** (`.env` o el archivo del servidor); en tu computadora no hay que tocar nada.

| Variable | Qué hace | Por defecto |
|---|---|---|
| `USAR_HTTPS=True` | Cookies de sesión y de formularios **solo por HTTPS** (`SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`) y HSTS | `False` (en `http://127.0.0.1:8000` una cookie «segura» no se guardaría y no podrías entrar) |
| `HSTS_SEGUNDOS` | Cuánto recuerda el navegador que este sitio es solo HTTPS (solo cuenta con `USAR_HTTPS=True`) | `3600` (una hora) |
| `CONFIAR_EN_PROXY=True` | Cree la cabecera `X-Forwarded-Proto` de nginx (`SECURE_PROXY_SSL_HEADER`) | `False` |
| `CSRF_TRUSTED_ORIGINS` | Orígenes con `https://` que pueden enviar formularios (hace falta detrás de un proxy con HTTPS) | vacío |
| `SECRET_KEY_FALLBACKS` | Claves viejas que aún se aceptan mientras se rota `SECRET_KEY` | vacío |

Siempre puestos, con o sin HTTPS: `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS = "DENY"` (nadie puede meter el sitio en un marco) y `SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"` (sin esta, el video de YouTube da «Error 153»: L5 cap. 14).

**El servidor** sigue usando su propio `ajustes_servidor.py` (que reescribe los mismos valores, con `HSTS = 3600`): lo que se agregó aquí es un respaldo, no un cambio de comportamiento. En el servidor basta con `USAR_HTTPS=True`.

**Cuidado con `CONFIAR_EN_PROXY`:** solo es seguro si **nadie** puede llegar a gunicorn sin pasar por nginx (en el servidor, gunicorn escucha en un socket interno). Si se activara con Django expuesto directamente, cualquiera podría fingir que su pedido llegó por HTTPS.

## `check --deploy`: cero avisos, tres silenciados a propósito
`python manage.py check --deploy` con la configuración de producción dice **«no issues (3 silenced)»** (comprobado por `tests/test_seguridad.py` en un proceso aparte). Las tres revisiones silenciadas, **cada una con su razón**:
- **W008 (`SECURE_SSL_REDIRECT`):** la redirección de HTTP a HTTPS la hace **Cloudflare** («Always Use HTTPS») antes de que el pedido llegue al servidor. El libro (L5 cap. 19) y la documentación de Django prefieren que la haga el servidor web del frente, no Django. **Esto lo debes confirmar tú en el panel de Cloudflare: yo no lo veo.**
- **W005 (HSTS con subdominios) y W021 (precarga de HSTS):** afectarían a **todo `yase.my`** y a todos sus subdominios (no solo a este sitio), y la precarga no se puede deshacer fácilmente (la documentación de Django advierte de problemas graves que son difíciles de deshacer). Se activarían solo si todo el dominio va por HTTPS y se decide a conciencia.
- Que las tres sean **solo esas** y que una clave débil (W009), `DEBUG` en producción (W018), la falta de `USAR_HTTPS` (W004, W012, W016) **sí** salten, lo vigilan pruebas.

## HSTS: cómo subirlo con seguridad
1. Empieza en `3600` (una hora: si algo sale mal, se olvida pronto).
2. Cuando confirmes que **todo** `yase.my` se sirve por HTTPS y que el sitio funciona, sube a un día (`86400`), luego a una semana, luego a un año (`31536000`) con `HSTS_SEGUNDOS` en el archivo de entorno.
3. **No** actives subdominios ni precarga sin entender que no tienen vuelta fácil.

## Riesgos aceptados (y por qué)
- **Pillow 13.0.0 — CVE-2026-137940** (`pip-audit` del 30-dic-2026, el único hallazgo de `requirements.txt`): una operación entera con `ImageMath` puede hacer caer el proceso con una imagen TIFF manipulada. **No hay versión corregida** (13.0.0 es la última). **El proyecto no usa `ImageMath`** (se buscó en todo el código: 0 usos) y la falla está en esa función, no en abrir imágenes. Las subidas solo usan `Image.open` y `verify()` para comprobar que una imagen es de verdad (un TIFF disfrazado de `.png` se abre un instante y se rechaza porque su formato no coincide con la extensión). **No es explotable aquí.** Cada tanto, repetir: `pip install pip-audit` en un entorno aparte y `pip-audit -r requirements.txt --no-deps --disable-pip` (no se agregó a `requirements.txt`: es una herramienta de revisión, no parte del sitio). Si sale una versión corregida, actualizar Pillow.
- **Hoy todo el sitio, panel incluido, está detrás de Cloudflare Access**, no de una verificación en dos pasos propia. Cuando el sitio se abra al público, `/admin/` debe **seguir** detrás de Cloudflare Access (una regla solo para esa ruta) o hay que agregar 2FA: esta etapa no lo hace. nginx limita los intentos de `/admin/login/`.
- **Las dependencias no tienen `--require-hashes`:** las versiones están fijadas (`requirements.txt`) pero no sus huellas.

## Lo que esto NO hace
- No es una auditoría ni una prueba de penetración. No se probó el sitio en vivo con un escáner de vulnerabilidades.
- No cambia el servidor (`servidor-casa`): sus cambios pendientes (nginx `25m`, gzip, caché con huella) siguen esperando el `sudo` del creador.
- **Aviso fuera del proyecto:** la carpeta personal del creador (`/home/osito`) tenía permisos `777` (cualquier usuario del equipo puede escribir en ella). `chmod 755 ~` lo corrige. No es del sitio, pero es la laptop donde viven `.env` y la llave de las copias.

## De dónde salió (regla de oro 1)
- **L5 cap. 19:** `check --deploy` y sus avisos, `SECRET_KEY` desde el entorno, cookies seguras, HTTPS y HSTS (empezar con un valor pequeño), y por qué la redirección conviene en el servidor web. **L6 cap. 15:** `SECRET_KEY` (`get_random_secret_key`), `DEBUG`, `ALLOWED_HOSTS`, cabecera `Host`. **L6 cap. 6:** HSTS con un valor pequeño al principio. **L5 cap. 14:** `SECURE_REFERRER_POLICY` y el «Error 153» de YouTube.
- **Los libros no tratan** `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS`, `X_FRAME_OPTIONS`, `SECRET_KEY_FALLBACKS` ni cómo escanear secretos (se buscó con `grep`). Se tomó de la **documentación de Django 6.0** (la leyó un agente: los resúmenes no son citas literales) y se **comprobó en la práctica**: la rotación con una sesión y un enlace de recuperar contraseña de verdad, y `check --deploy` en un proceso aparte con y sin `USAR_HTTPS`.
- El grafo de conocimiento (graphify) no aportó nada: devolvió material de otros proyectos.
