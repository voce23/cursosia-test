# El servidor de Cursosia: qué es, cómo se instala de cero y qué se probó (etapas 51 y 52)

El sitio corre en **un servidor propio** (la PC vieja de casa, Debian 13), detrás de un túnel de Cloudflare. Todo lo que lo instala y lo mantiene vive en **otro proyecto, `servidor-casa`** (fuera de este repositorio: el LMS no depende de él). Aquí está lo que el LMS necesita saber de ese servidor.

```
visitante → Cloudflare (Access + túnel) → cloudflared → nginx (puerto 80) → gunicorn (socket de archivo) → Django
                                                                         ↘ PostgreSQL (solo escucha dentro del equipo)
```
- **nginx** entrega los estáticos (con huella: un año de caché), limita los intentos en `/admin/login/`, corta lo que pasa de 25 MB y comprime el CSS y el HTML.
- **gunicorn** (2 procesos × 2 hilos) habla con nginx por un socket de archivo, como usuario propio del sitio (`s_cursosia`), con el servicio de systemd endurecido.
- **Django** corre con `ajustes_servidor.py`, un archivo que el instalador genera **fuera del repositorio** y que parte de `config.settings`. Las claves vienen de `/etc/sitios/cursosia.env` (solo lo lee root y el usuario del sitio).

## Instalar en un servidor limpio (comprobado)
Desde la carpeta `servidor-casa/sitios` (en el servidor, con `sudo`):
```
sudo ./base.sh                       # nginx, PostgreSQL, firewall, fail2ban, SSH solo con llave, copias, actualizaciones automáticas
sudo ./tunel.sh                      # (si hay túnel de Cloudflare) pide el token en silencio
sudo sitio alta django cursosia lms.yase.my https://github.com/<usuario>/<repositorio>.git main --cloudflare
sudo sitio manage cursosia createsuperuser
sudo ./verificar.sh                  # 27 revisiones del servidor
python comprobar_sitio.py http://<servidor> --host lms.yase.my --https    # las 49 del sitio, desde otra computadora
```
`--cloudflare` es para un sitio detrás del túnel de Cloudflare (ver «La IP del visitante»). Sin túnel: no se pone y el sitio queda en HTTP, o `--https` si hay HTTPS delante por otro camino.

### El archivo de entorno que crea `sitio alta`
`/etc/sitios/cursosia.env` lleva `SECRET_KEY` y la contraseña de la base (generadas al azar, 100 y 48 caracteres), `ALLOWED_HOSTS`, `USAR_HTTPS` y `CSRF_TRUSTED_ORIGINS` (con `--cloudflare`), `CABECERA_IP_CLIENTE=X-Real-IP` (con `--cloudflare`) y, **comentadas**, las variables opcionales: `EMAIL_*`, `DEFAULT_FROM_EMAIL` y `SECRET_KEY_FALLBACKS`. Para activarlas se quita el `#`, se llena y se corre `sudo sitio actualizar cursosia`. Qué es cada una y cómo se rota: `docs/SECRETOS.md`. **Sin `EMAIL_HOST` los correos (y los enlaces de recuperar contraseña) salen escritos en el registro y no llegan a nadie.**

## La IP del visitante (Cloudflare)
Detrás de un túnel, nginx ve cada pedido venir de la **misma máquina** (cloudflared), y gunicorn, por un socket de archivo, entrega `REMOTE_ADDR` **vacío** (comprobado con gunicorn 23.0.0). Sin arreglarlo, el límite de intentos de nginx sería **uno solo para todo el mundo**, y el de la aplicación no podría limitar por IP (ver `docs/SEGURIDAD.md`).

Lo que hace `--cloudflare` (en `sitio alta` y en `sitio dominio <nombre> <dominio> --cloudflare`):
1. **nginx (módulo `realip`):** si el pedido llega desde este mismo equipo (`127.0.0.1` o `::1`: solo cloudflared), la dirección del visitante pasa a ser la de la cabecera `CF-Connecting-IP` que puso Cloudflare. **Si llega de cualquier otro lado, la cabecera se IGNORA**: no se puede falsificar desde afuera.
2. **La aplicación** lee la IP de `X-Real-IP`, que nginx pone él mismo (`CABECERA_IP_CLIENTE=X-Real-IP`), ya corregida.

**Comprobado en una máquina virtual con nginx y gunicorn reales (30-dic-2026):**
- Un fallo de entrada llegado desde el equipo con `CF-Connecting-IP: 198.51.100.5` quedó anotado por la aplicación con **esa IP**; cinco fallos la bloquearon (429, aunque la contraseña fuera la buena) y **otro visitante no fue bloqueado**.
- El mismo pedido con `CF-Connecting-IP` y `X-Real-IP` **falsificados desde una conexión que no es local**: la aplicación anotó la IP **real** de la conexión (`10.0.2.2`), no las inventadas.
- El límite de `/admin/login/` de nginx es **por visitante**: una IP que se pasó no bloquea a otra.
- **No se probó con Cloudflare ni con cloudflared reales** (el sitio está detrás de Cloudflare Access): eso depende de que el túnel entregue los pedidos desde `127.0.0.1` o `::1`, que es lo normal con cloudflared en el mismo equipo. Para comprobarlo en el servidor real: falla una contraseña a propósito con un usuario inventado y mira el panel «Intentos»: la columna IP debe ser **la tuya**, no `127.0.0.1` ni vacía.

## Lo que se probó para escribir esto (30-dic-2026)
En una **máquina virtual Debian 13 recién creada** (sin nada instalado), con el código de las etapas 48 y 50 clonado desde GitHub:
- `base.sh` y `sitio alta django … --cloudflare` terminaron bien; `verificar.sh` del servidor: **27 bien, 0 con fallo** (incluye las 3 revisiones nuevas de `realip`).
- `comprobar_sitio.py` contra el sitio: **49 bien, 0 avisos, 0 fallas** (con el curso de ejemplo publicado). El CSS y el HTML viajan comprimidos y el aviso de `gzip` que el servidor real todavía muestra **desaparece**: confirma que los cambios de nginx que esperan tu `sudo` (25 MB, gzip, caché con huella) funcionan en un servidor limpio.
- `sitio actualizar` de la etapa 48 a la 50 aplicó la migración `cuentas.0003` y guardó la versión anterior y la copia (ver `docs/PUBLICAR.md`).

### Defectos que esa prueba encontró (y se corrigieron)
1. **`base.sh` habría roto nginx en tu servidor.** El cambio pendiente de las etapas 44 agregaba `server_tokens off;` a `00-comunes.conf`, pero **Debian 13 ya lo trae en `nginx.conf`**: nginx daba «directive is duplicate» y, mientras estuviera así, **todo `sitio actualizar` fallaba** (comprueba nginx antes de recargar). Ahora solo se agrega si falta. *Si hubieras aplicado ese cambio sin esta prueba, las actualizaciones se habrían detenido.*
2. **Una copia hecha en el mismo minuto pisaba a la anterior** (los nombres llevaban solo `HHMM`). Con `sitio volver --con-base`, la copia «de antes de actualizar» se sobrescribía con la que `volver` hace antes de actuar, y la base «restaurada» era la actual. Ahora los nombres llevan segundos y **nunca se pisa una copia** (si el nombre existe, se agrega `-2`, `-3`…).
3. **`verificar.sh` exigía `php-fpm` aunque no hubiera ningún sitio Laravel.** `base.sh` borra el pool por defecto de PHP y, sin pool, `php-fpm` no arranca tras un reinicio: lo mostró tu servidor real al volver a encenderse el 30-dic (26 bien, 1 fallo). El servidor estaba bien; la revisión era la equivocada. Ahora solo se exige con un sitio Laravel.
4. **`base.sh` no dejaba la regla que rechaza dominios desconocidos en un Debian recién instalado** (confundía el sitio `default` del paquete de nginx con una instalación antigua). Se notaba solo ejecutándolo dos veces; lo encontró la prueba de restaurar (etapa 54, `docs/COPIAS.md`).
5. **`sitio dominio <sitio> <su-mismo-dominio> --cloudflare` siempre fallaba** («ese dominio ya está en otro sitio»): la revisión contaba al propio sitio. Lo encontró el dueño en su servidor real el 31-dic-2026 (el caso de pasar un sitio existente a `--cloudflare` no se había probado). Corregido; hace falta tener `sitio.sh` actualizado en el servidor.
6. (De la etapa 53) `sitio volver` dos veces seguidas intentaba deshacer migraciones que el código viejo no conoce; ahora solo deshace las que el código al que vuelve no tiene.

## Aplicarlo en tu servidor real (te toca a ti: usa `sudo`)
El servidor de casa **todavía corre las herramientas anteriores**: lo de esta etapa y los cambios de nginx de las etapas 44 siguen sin aplicarse. **Corre los comandos desde la carpeta `servidor-casa`** (el primer intento del 30-dic falló porque se corrió desde `lms`: `scp` no encontró `sitios/base.sh`, y los demás comandos usaron las herramientas viejas, sin cambiar nada):
```
cd ~/Documentos/PROYECTOS/servidor-casa
scp sitios/* servidor-casa:sitios/            # toda la carpeta: base.sh instala también el horario y las herramientas de copias
ssh -t servidor-casa 'cd ~/sitios && sudo ./base.sh'
ssh -t servidor-casa 'sudo sitio dominio cursosia lms.yase.my --cloudflare'     # activa realip, USAR_HTTPS y la IP real; vuelve a desplegar
ssh -t servidor-casa 'cd ~/sitios && sudo ./verificar.sh'                        # debe dar 0 con fallo
```
Después, desde tu laptop: `python comprobar_sitio.py http://192.168.0.117 --host lms.yase.my --https` debe dar **0 avisos** (hoy da 1: el CSS sin comprimir).

## Lo que esto NO hace
- No se probó con Cloudflare ni con el hardware real (disco, red). No se midió cuánto tarda el sitio en volver tras un reinicio de gunicorn ni se garantiza que no haya un corte de unos segundos al actualizar.
- Solo hay **un servidor**: si se apaga, el sitio no está (pasó el 30-dic: estaba apagado).
- Un servidor limpio se instala con `base.sh` y `sitio alta`, pero **los datos** (base y archivos subidos) se restauran desde una copia (`docs/COPIAS.md`, etapa 54).
