# Seguridad de Cursosia: qué está puesto, qué se aceptó y qué falta (etapas 49 y 50)

Los secretos (dónde viven, cómo se cambian, qué hacer si se filtra) están en `docs/SECRETOS.md`. Aquí: los ajustes de producción (etapa 49), la política de contenido y el límite de intentos (etapa 50).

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

## Política de contenido (CSP, etapa 50)
La cabecera `Content-Security-Policy` le dice al navegador qué puede cargar la página. La trae el middleware de Django 6 (`ContentSecurityPolicyMiddleware`) con la política `POLITICA_CSP` de `config/settings.py`:

| Directiva | Valor | Por qué |
|---|---|---|
| `default-src` | `'self'` | Todo lo que no se nombra abajo, solo de este sitio |
| `script-src` | `'self'` | **Solo scripts de este sitio y ninguno en línea**: si alguien lograra meter un `<script>` en una página, no correría. Es lo que más importa |
| `style-src` | `'self' 'unsafe-inline'` | **Aceptado a propósito:** los colores de la marca viven en un `<style>` de `base.html`, la página 500 es autónoma y el panel de Django usa algunos estilos en línea. El riesgo grave son los scripts, no los estilos |
| `img-src` | `'self' data:` | Las imágenes del sitio (y las `data:` que usa el panel) |
| `frame-src` | `https://www.youtube-nocookie.com` | **El único sitio externo:** el video de las lecciones |
| `object-src` | `'none'` | Sin `<object>`/`<embed>` |
| `base-uri`, `form-action` | `'self'` | Nadie puede cambiar la base de los enlaces ni mandar un formulario a otro sitio |
| `frame-ancestors` | `'none'` | Nadie puede meter el sitio en un marco (igual que `X-Frame-Options: DENY`) |

`font-src`, `connect-src` y `media-src` también son `'self'`. **Sin nonce:** con un nonce la cabecera cambiaría en cada pedido y no se podría guardar en el caché de Cloudflare (la documentación de Django avisa de no cachear respuestas completas con nonce).

**Salida de emergencia:** `CSP_SOLO_REPORTAR=True` en el entorno deja la misma política solo como aviso en la consola del navegador (cabecera `Content-Security-Policy-Report-Only`): no bloquea nada. Úsala si algo se rompiera tras un cambio y quieres ver qué fue sin dejar el sitio roto.

**Lo que se comprobó en Chrome de verdad (30-dic-2026, servidor local con `DEBUG=True` y datos de prueba, un video público de YouTube):**
- Páginas públicas (inicio, cursos, curso, contacto, entrar, registro, recuperar, «Acerca de», 404): **0 violaciones** en la consola.
- **La política se hace cumplir:** un `<script>` en línea que se le metió a la fuerza **no corrió** y un script de `example.com` **no cargó** (la consola lo dijo: «violates the following Content Security Policy directive: script-src 'self'»).
- La lección con el video de YouTube: el reproductor **se ve** (sin «Error 153»), sus pedidos a `youtube-nocookie.com` dieron 200 y 204, y no hubo ninguna violación (sí dos avisos que no son de la política: `web-share` en el atributo `allow` del marco —preexistente— y uno propio de YouTube).
- Los formularios siguen funcionando (`form-action 'self'`): marcar una lección como completada, enviar el contacto, entrar.
- **El panel** (inicio, usuarios, ficha de un usuario, intentos, cursos, ficha de un curso, importar lecciones, pedidos, ajustes del sitio, páginas, grupos): 0 violaciones, **y su JavaScript funciona** (escribir un título en «Nuevo curso» llena la dirección corta con las teclas reales). Los 14 scripts del panel son archivos de `/static/admin/`, ninguno en línea.
- Pruebas automáticas (`tests/test_csp.py`): la cabecera completa en cada respuesta (incluidos un 404 y un 500), que ninguna plantilla ni página (con datos, y las del panel) tenga un `<script>` en línea, un manejador `onclick=…` o un enlace `javascript:`, y que el único marco sea el de YouTube.

**Límites y cosas que conviene saber:**
- **Si Cloudflare Web Analytics inyecta su script**, la política lo bloquea (aparece un error en la consola, el sitio sigue igual). Si lo quieres, agrega su origen a `script-src` y dilo en la política de privacidad.
- **`form-action 'self'` y Cloudflare Access:** si la sesión de Cloudflare Access caduca justo mientras alguien llena un formulario, el navegador (Chrome) puede bloquear el envío en vez de llevarlo a la pantalla de acceso (la redirección va a otro origen). Se arregla recargando la página; el contenido escrito se pierde.
- No hay un receptor de informes de violaciones (Django no trae uno): las violaciones solo se ven en la consola del navegador.
- Los archivos de `/static/` los entrega nginx sin esta cabecera (no la necesitan: no son páginas).

## Límite de intentos (etapa 50)
Hasta ahora solo `/admin/login/` tenía límite, y estaba en nginx. Ahora la aplicación frena, **desde la base de datos** (funciona igual con los 2 procesos de gunicorn):

| Qué | Máximo | Ventana | Qué pasa al pasarse |
|---|---|---|---|
| Contraseñas equivocadas al entrar (`/entrar/` **y** `/admin/login/`) | 5 por usuario y 20 por IP | 15 min | Ni siquiera se prueba la contraseña (la correcta tampoco sirve): mensaje con cuánto esperar, estado **429** y cabecera `Retry-After` |
| Pedidos de recuperar la contraseña | 3 por correo y 10 por IP | 1 hora | **No se manda nada y la respuesta es la misma de siempre** (que no sirva para sondear qué correos existen) |
| Intentos de crear una cuenta (salgan bien o mal) | 10 por IP | 1 hora | 429 con aviso y cuánto esperar |
| Mensajes de contacto guardados | 5 por IP | 1 hora | 429, el mensaje no se guarda ni avisa al dueño, y lo escrito se conserva en el formulario |

Los números de «entrar» se cambian en el entorno (`ENTRAR_MAX_POR_USUARIO`, `ENTRAR_MAX_POR_IP`, `ENTRAR_VENTANA_MINUTOS`); `LIMITAR_INTENTOS=False` apaga todo (salida de emergencia por si un error de configuración bloqueara a todos).

**Cómo está pensado:**
- **Lo bloqueado no se anota:** la espera no se alarga sola mientras alguien insiste.
- **Entrar bien** borra los fallos de ese usuario de **su** contador, pero **no** los de la IP (si no, entrar a una cuenta propia limpiaría los fallos hechos desde esa IP).
- **«Ana», «ANA» y « ana »** cuentan como el mismo usuario.
- **Lo que se guarda:** la acción, la IP (una IPv6 por su bloque /64) y la hora, y una **huella** (HMAC con la `SECRET_KEY`) del usuario o correo: **nunca el texto** (más de una persona pega su contraseña en el cuadro del usuario; se probó). Se borra solo a las 24 horas. Dicho en la política de privacidad.
- **Panel «Intentos (límite de abuso)»** (solo dueño): se ve cuándo, qué, IP y los primeros 8 caracteres de la huella; se **busca** por usuario, correo o IP (se calcula la huella de lo que escribas); la acción **«Desbloquear»** borra todo lo de ese usuario y esa IP. Probado en Chrome.

### La IP del visitante: **esto lo configuras tú**
Detrás de Cloudflare y nginx, la dirección que ve Django no es la del visitante. **Se comprobó con gunicorn 23.0.0 real: por un socket de archivo, `REMOTE_ADDR` llega VACÍO.** Por eso:
- **Sin configurar nada**, no se limita por IP (nunca se comparte un solo contador entre todos: bloquearía a todo el mundo). Solo funcionan los límites **por usuario y por correo** (entrar y recuperar); los de crear cuenta y contacto, que son solo por IP, **no limitan nada todavía**.
- **Para activarlos (etapa 51):** en el servidor, `sudo sitio dominio cursosia lms.yase.my --cloudflare`. Hace dos cosas: nginx toma la IP del visitante de `CF-Connecting-IP` **solo si el pedido llega desde el propio equipo (cloudflared)** y la aplicación la lee de `X-Real-IP` (`CABECERA_IP_CLIENTE=X-Real-IP`, que pone nginx ya corregida). Así **la cabecera no se puede falsificar desde afuera**: de una conexión que no es local se ignora (probado en una máquina virtual: `docs/SERVIDOR.md`). Antes de esto había que poner `CABECERA_IP_CLIENTE=CF-Connecting-IP` a mano, y esa cabecera solo se podía creer si el pedido había pasado por Cloudflare; con `realip` ya no depende de eso.
- **Cómo comprobar que quedó bien:** después de ponerla, falla una contraseña a propósito y mira el panel «Intentos»: la columna **IP debe ser la tuya** (no vacía). Si queda vacía, la cabecera no está llegando. **No lo pude probar con Cloudflare real** (el sitio está detrás de Cloudflare Access): sí con la cabecera simulada en pruebas y con gunicorn por socket.
- **El límite de nginx en `/admin/login/`** (5 por minuto) usa la dirección que ve nginx. Detrás del túnel, esa es la de cloudflared (la misma para todos), así que el límite sería **global**. `--cloudflare` lo arregla con el mismo `realip` (probado en la máquina virtual: una IP que se pasa no bloquea a otra). **En tu servidor real todavía no está aplicado** (`docs/SERVIDOR.md`, «Aplicarlo en tu servidor real»).

**Límites de esta etapa:** quien ataca desde muchas IP distintas pasa el límite por IP (el límite por usuario sigue); **bloquear a un usuario es posible** (cualquiera puede gastarle los 5 intentos durante 15 minutos: se aceptó, y la recuperación de contraseña por correo sigue funcionando); cuenta primero y bloquea después, así que dos pedidos simultáneos pueden pasarse un poco del máximo (no es una frontera de dinero). No hay CAPTCHA ni verificación en dos pasos.

## Riesgos aceptados (y por qué)
- **Pillow 13.0.0 — CVE-2026-137940** (`pip-audit` del 30-dic-2026, el único hallazgo de `requirements.txt`): una operación entera con `ImageMath` puede hacer caer el proceso con una imagen TIFF manipulada. **No hay versión corregida** (13.0.0 es la última). **El proyecto no usa `ImageMath`** (se buscó en todo el código: 0 usos) y la falla está en esa función, no en abrir imágenes. Las subidas solo usan `Image.open` y `verify()` para comprobar que una imagen es de verdad (un TIFF disfrazado de `.png` se abre un instante y se rechaza porque su formato no coincide con la extensión). **No es explotable aquí.** Cada tanto, repetir: `pip install pip-audit` en un entorno aparte y `pip-audit -r requirements.txt --no-deps --disable-pip` (no se agregó a `requirements.txt`: es una herramienta de revisión, no parte del sitio). Si sale una versión corregida, actualizar Pillow.
- **Hoy todo el sitio, panel incluido, está detrás de Cloudflare Access**, no de una verificación en dos pasos propia. Cuando el sitio se abra al público, `/admin/` debe **seguir** detrás de Cloudflare Access (una regla solo para esa ruta) o hay que agregar 2FA: esta etapa no lo hace. nginx limita los intentos de `/admin/login/`.
- **Las dependencias no tienen `--require-hashes`:** las versiones están fijadas (`requirements.txt`) pero no sus huellas.

## Lo que esto NO hace
- No es una auditoría ni una prueba de penetración. No se probó el sitio en vivo con un escáner de vulnerabilidades.
- No cambia el servidor (`servidor-casa`): sus cambios pendientes (nginx `25m`, gzip, caché con huella) siguen esperando el `sudo` del creador. El límite de IP y las cookies seguras dependen de variables del archivo de entorno que edita el creador (`CABECERA_IP_CLIENTE`, `USAR_HTTPS`).
- **Aviso fuera del proyecto:** la carpeta personal del creador (`/home/osito`) tenía permisos `777` (cualquier usuario del equipo puede escribir en ella). `chmod 755 ~` lo corrige. No es del sitio, pero es la laptop donde viven `.env` y la llave de las copias.

## De dónde salió (regla de oro 1)
- **L5 cap. 19:** `check --deploy` y sus avisos, `SECRET_KEY` desde el entorno, cookies seguras, HTTPS y HSTS (empezar con un valor pequeño), y por qué la redirección conviene en el servidor web. **L6 cap. 15:** `SECRET_KEY` (`get_random_secret_key`), `DEBUG`, `ALLOWED_HOSTS`, cabecera `Host`. **L6 cap. 6:** HSTS con un valor pequeño al principio. **L5 cap. 14:** `SECURE_REFERRER_POLICY` y el «Error 153» de YouTube.
- **Los libros no tratan** `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS`, `X_FRAME_OPTIONS`, `SECRET_KEY_FALLBACKS` ni cómo escanear secretos (se buscó con `grep`). Se tomó de la **documentación de Django 6.0** (la leyó un agente: los resúmenes no son citas literales) y se **comprobó en la práctica**: la rotación con una sesión y un enlace de recuperar contraseña de verdad, y `check --deploy` en un proceso aparte con y sin `USAR_HTTPS`.
- **Etapa 50:** L5 cap. 19 trae la CSP de Django 6 (`SECURE_CSP`, `CSP.NONCE`, middleware); el código de `django/utils/csp.py` y `django/middleware/csp.py` se leyó directamente. **Los libros no tratan el límite de intentos** (se buscó con `grep`): el diseño es propio y se comprobó en Chrome. Se verificó en la práctica lo que no estaba en ningún libro: que el navegador HACE cumplir la política (script en línea y externo bloqueados), que el panel de Django funciona bajo ella, y que `REMOTE_ADDR` es vacío con gunicorn por socket.
- El grafo de conocimiento (graphify) no aportó nada: devolvió material de otros proyectos.
