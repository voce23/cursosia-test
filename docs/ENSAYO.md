# El ensayo general con gunicorn y nginx (etapa 44)

Probar el sitio como corre en el servidor: `DEBUG=False`, gunicorn detrás de nginx. Con el servidor de desarrollo (`runserver`) y `DEBUG=True` muchas cosas «funcionan» porque Django las hace por ti (sirve los estáticos, muestra los errores en pantalla, perdona los archivos que faltan). El ensayo busca lo que pasa cuando eso ya no ocurre.

## Qué se ensayó
Las piezas **reales**, en esta computadora y sin `sudo`: gunicorn 23.0.0 (la misma versión del servidor, con sus mismas opciones: socket, 2 procesos × 2 hilos, 30 s) y el nginx instalado en el sistema, corrido como usuario normal en un puerto alto. Los ajustes de producción (`ajustes_servidor.py`) y la configuración de nginx (`base.sh` + `sitio.sh`) se generaron **a partir del texto real** de las plantillas del repositorio `servidor-casa`; solo cambian las rutas, el puerto y el nombre del servidor. Base de datos temporal, `collectstatic` y `check --deploy`.

Se le pasó, además, el recorrido **`comprobar_sitio.py`**: 47 comprobaciones desde afuera, como lo haría un visitante.

## Qué encontró (antes de arreglar nada)
| # | Hallazgo | Gravedad | Cómo se vio |
|---|---|---|---|
| 1 | **Un error 500 no dejaba NINGUNA línea** en el registro (ni el traceback ni el mensaje). El servidor ni siquiera guarda el registro de accesos de gunicorn: un fallo habría pasado desapercibido. | Grave | Una dirección que falla a propósito, con gunicorn y nginx reales: la persona veía «Server Error (500)» y el registro quedaba vacío. |
| 2 | Una guía **válida** de casi 20 MB recibía el **413 de nginx** (una página blanca, en inglés) y nunca se veía el aviso de la aplicación. | Medio | Se subieron guías de 19 MB, 20 MB menos 1000 bytes, 22 MB y 26 MB desde el panel, en Chrome, a través de nginx. |
| 3 | Las páginas 404 y 500 eran el texto pelado de Django, en inglés, sin menú ni camino de vuelta. | Medio | Recorrido de ensayo. |
| 4 | El CSS viajaba sin comprimir; nginx decía su versión en la cabecera `Server`. | Menor | Recorrido de ensayo. |
| 5 | `nosniff`, `X-Frame-Options` y `Referrer-Policy` salen **dos veces** (una de nginx y otra de Django). | Solo desorden | **No es un riesgo:** se probó en Chrome que, con los duplicados, un sitio de otro origen **no** puede incrustar la página (`Refused to display … X-Frame-Options 'deny'`). No se cambió. |

## Qué se cambió
**En este proyecto (`lms`):**
- **Registro de errores** (`LOGGING` en `config/settings.py`): los errores van a la salida de errores, que gunicorn y systemd recogen en `journald`. Nivel `ERROR`, así los 404 de los robots (`/wp-login.php`…) no llenan el registro. El logger `django.security.DisallowedHost` se silencia: un `Host` que no está permitido lo mandan los robots todos los días y Django lo registraría con un traceback entero.
- **Páginas de error propias**: `templates/404.html`, `403.html` y `403_csrf.html` (con el diseño del sitio, en español, con camino de vuelta) y `500.html` (**autónoma**: sin base de datos, sin menú y sin archivos estáticos, porque un 500 puede ocurrir justo cuando eso falla). Una página de error no declara dirección canónica.
- **No hay `400.html`**, a propósito: Django dibuja esa plantilla *con* el pedido, y mi contexto lee el host; con un `Host` no permitido volvería a fallar. La página 400 integrada de Django alcanza para un caso que solo provocan robots (hay una prueba).
- **`comprobar_sitio.py`**: el recorrido de ensayo, reutilizable contra cualquier dirección.
- **Conexiones persistentes** a la base: `CONN_MAX_AGE` y `CONN_HEALTH_CHECKS` como opciones del `.env` (apagadas en tu computadora).

**En `servidor-casa` (plantillas de nginx y de los ajustes del servidor; requieren tu `sudo` para aplicarse):**
- `client_max_body_size 25m` (5 MB de margen sobre el límite de 20 MB de la guía) y, si alguien lo pasa, una página en español en lugar de la blanca.
- `gzip_types` con CSS, texto, JSON y SVG; `server_tokens off`.
- Caché de **un año** solo para los archivos con huella en el nombre (`estilos.44db85a1d1ad.css`); el resto de `/static/` sigue en 7 días.
- `CONN_MAX_AGE = 60` con `CONN_HEALTH_CHECKS` en `ajustes_servidor.py`.

## Resultados, antes y después (ensayo local)
| | Antes | Después |
|---|---|---|
| Recorrido de ensayo | 43 bien, 4 avisos | **47 bien, 0 avisos, 0 fallas** |
| Error 500 en el registro | ninguna línea | `ERROR django.request: Internal Server Error: /…` con su traceback |
| Guía de 20 MB − 1000 bytes | 413 de nginx (página blanca) | se guarda |
| Guía de 22 MB | 413 de nginx | el aviso de la aplicación: «El archivo pesa demasiado: el máximo son 20 MB.» |
| Guía de 26 MB | 413 de nginx (página blanca, en inglés) | página en español de nginx |
| Guía de 19 MB: subir y bajar | — | sube; se descarga **idéntica byte a byte** (`sha256`) con su nombre limpio |
| Pedidos por segundo (4 conexiones, 3 rondas) | 164 (mediana 22,6 ms, p95 33 ms) | **365** (mediana 10,2 ms, p95 17 ms) con `CONN_MAX_AGE = 60` |

El rendimiento se midió alternando el valor (0 → 60 → 0) para descartar que fuera el orden. Es de laboratorio: esta laptop y `localhost`.

## Contra el servidor real (solo lecturas)
`comprobar_sitio.py` por `ssh`, antes de subir esta etapa: **41 bien, 3 avisos, 0 fallas.** Los 3 avisos son el CSS sin comprimir y el 404 pelado (dos avisos). Lo encontrado de más: nginx corta la conexión sin responder (código 444) ante un dominio desconocido, a propósito, y el script lo tomaba como un fallo total; ahora lo reconoce como correcto.

## Cómo repetirlo
**Un recorrido contra cualquier sitio** (solo GET; no cambia nada):
```
python comprobar_sitio.py http://127.0.0.1:8000
python comprobar_sitio.py https://lms.ejemplo.com --con-post
ssh servidor-casa 'python3 - http://127.0.0.1 --host lms.yase.my --https' < comprobar_sitio.py     # por dentro del servidor, como llega desde Cloudflare
```
Cada línea dice `OK`, `AVISO` o `FALLA`; con alguna `FALLA` termina con código 1. `--https` manda `X-Forwarded-Proto: https`, como Cloudflare.

**El ensayo completo** (gunicorn + nginx reales), en una carpeta temporal:
1. Un entorno aparte con `requirements.txt` y `gunicorn==23.0.0`; una base temporal; `collectstatic` con `DEBUG=False`.
2. Una copia de `ajustes_servidor.py` (de `sitio.sh`) con rutas locales y `USAR_HTTPS=True`.
3. `nginx.conf` armado con `00-comunes.conf`, el bloque del sitio y `sitio-proxy.conf` de `servidor-casa` (cambiando solo `listen`, `server_name`, las rutas y el socket), y `/usr/sbin/nginx -p <carpeta> -c <conf>`. **El socket de Unix debe tener menos de 108 caracteres de ruta** (si no, nginx no arranca).
4. gunicorn con `--bind unix:/tmp/…sock --umask 007 --workers 2 --threads 2 --timeout 30`, y `python comprobar_sitio.py http://127.0.0.1:<puerto> --https --con-post`.
5. Para provocar un 500 se usó una dirección que falla **solo en el ensayo** (un `ROOT_URLCONF` aparte, fuera del proyecto).

## Cómo mirar los errores en el servidor
Los errores 500 ahora salen en `journald`: `sudo journalctl -u sitio-cursosia -p err -n 50`. (El registro de accesos está en `/var/log/nginx/`.)

## Para aplicar lo de nginx en el servidor (lo corres tú, con `sudo`)
```
scp ~/Documentos/PROYECTOS/servidor-casa/sitios/base.sh ~/Documentos/PROYECTOS/servidor-casa/sitios/sitio.sh servidor-casa:sitios/
ssh servidor-casa
cd ~/sitios && sudo ./base.sh && sudo sitio actualizar cursosia main
```
`base.sh` se puede repetir sin romper nada (instala la configuración común y el comando `sitio` nuevo); `sitio actualizar` hace una copia cifrada antes, regenera la configuración del sitio y de los ajustes, y recarga nginx (con `nginx -t` antes). Después: `ssh servidor-casa 'python3 - http://127.0.0.1 --host lms.yase.my --https' < comprobar_sitio.py` debe dar **0 avisos**.

## Lo que dicen los libros, y lo que no
Leídos antes de seguir, tras la observación del creador (la regla de oro 1 pide hacerlo antes de cada etapa):
- **L6, cap. 15 «Deploying a Django Project»** (completo): la arquitectura servidor web + servidor de aplicaciones; `check --deploy`; `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, cookies seguras; **páginas de error propias** (`400.html`, `403.html`, `404.html`, `500.html` en la carpeta raíz de plantillas); **`CONN_MAX_AGE` y `CONN_HEALTH_CHECKS`**; `LOGGING` persistente; `ADMINS` (el 500 llega por correo). → de aquí salen las páginas de error, las conexiones persistentes y el registro.
- **L5, cap. 19 «Going Live»** (secciones de estáticos con nginx, `check --deploy`, hosts, SSL y CSP): nginx sirve `/static/` con `alias` desde `STATIC_ROOT`; los errores de nginx a `stderr`. Trae además la **CSP integrada de Django 6** (`SECURE_CSP`, `ContentSecurityPolicyMiddleware`): **va en la etapa de seguridad (49–50)**.
- **Los libros NO dicen nada** de `client_max_body_size`, de `X-Forwarded-Proto` ni de `SECURE_PROXY_SSL_HEADER`, ni de qué pasa con un 413 junto al límite: eso se **comprobó en la práctica** (arriba). Tampoco de los duplicados de cabeceras.
- **Diferencia a declarar:** L5 sirve también `/media/` con nginx; aquí **no** se publica (decisión del video 33, comprobada en cada recorrido).
- **El código fuente de Django** (en `.venv`) confirmó lo que su documentación deja sin decir: `server_error` dibuja `500.html` con `Context: None` y sin pedido (por eso es autónoma); `page_not_found` y `permission_denied` sí reciben el pedido; con `DEBUG=False` el handler de consola de `DEFAULT_LOGGING` está filtrado y el de correo no tiene destinatarios.
- **Documentación oficial leída** (nginx, Django y Google): `gzip_types` por defecto es solo `text/html`; `client_max_body_size` devuelve 413 si el cuerpo del pedido lo excede (lo que el ensayo mostró: cuenta el cuerpo entero, no solo el archivo). **No se pudo leer** la documentación de gunicorn (`docs.gunicorn.org` y `gunicorn.org` daban 404): no se afirma nada sobre su número de procesos ni su `timeout`.

## Lo que no se probó
- **Cloudflare, el túnel, HTTPS real, `systemd` y los límites de tu proveedor de internet.** El ensayo prueba la aplicación, gunicorn y la configuración de nginx. `X-Forwarded-Proto: https` se simuló con una cabecera.
- Las plantillas de `servidor-casa` **en el servidor real**: se probó su texto en un nginx local, no con `sudo ./base.sh` allá.
- Subir una guía de 25 MB *exactos* ni una conexión lenta (el tiempo de espera de 30 s de gunicorn no se ejercitó con una subida lenta; por defecto nginx recibe el pedido completo antes de pasárselo a gunicorn, pero eso no se comprobó ni se leyó en su documentación).
- Dos importaciones o descargas simultáneas de archivos grandes.
- Windows y Mac.
