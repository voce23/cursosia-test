# Los secretos de Cursosia: dónde viven, quién los ve y cómo se cambian (etapa 49)

Un **secreto** es todo dato que, si lo ve alguien que no debe, le da acceso al sitio, a la base o a las cuentas de las personas. **Nunca van en Git, ni en el chat, ni en una captura.** Viven solo en el archivo de entorno de cada equipo.

## Dónde vive cada uno
| Secreto | Variable | En tu computadora | En el servidor | Qué pasa si se filtra |
|---|---|---|---|---|
| Clave secreta de Django | `SECRET_KEY` | `lms/.env` | `/etc/sitios/cursosia.env` | Se pueden fabricar sesiones, enlaces de recuperar contraseña y firmas: **entran a cualquier cuenta** |
| Contraseña de la base | `DB_PASSWORD` | `lms/.env` | `/etc/sitios/cursosia.env` | Lectura y escritura de todos los datos (solo si además llegan a PostgreSQL: en el servidor solo escucha dentro del equipo) |
| Contraseña del correo | `EMAIL_HOST_PASSWORD` | `lms/.env` (vacía) | `/etc/sitios/cursosia.env` | Mandan correos en nombre del sitio |
| Claves viejas (al rotar) | `SECRET_KEY_FALLBACKS` | normalmente vacía | `/etc/sitios/cursosia.env` | Igual que `SECRET_KEY`: es una clave de verdad |
| Llave de las copias (age, privada) | — | `~/.config/age/servidor-casa.key` | **no está en el servidor** | Abre las copias de seguridad cifradas. Sin ella, no se pueden restaurar |
| Acceso a GitHub (SSH o token) | — | tu laptop | el servidor no guarda ninguna | Cambiar el código del sitio |
| Túnel de Cloudflare y su acceso | — | — | en el servidor, fuera de este proyecto | Entrar al sitio saltándose Cloudflare Access |

`USAR_HTTPS`, `HSTS_SEGUNDOS`, `CONFIAR_EN_PROXY`, `CSRF_TRUSTED_ORIGINS`, `ALLOWED_HOSTS`, `SITIO_URL` y `DEBUG` **no son secretos** (son configuración), pero se leen del mismo lugar.

`.env.example` es el **molde**: lista todas las variables, **sin valores reales**. Una prueba (`tests/test_secretos.py`) comprueba que el molde tenga cada variable que lee el proyecto y ninguna que sobre.

## Quién los ve
- **Tú**, como dueño del equipo y del servidor.
- **Claude Code**, en tu laptop: puede leer `lms/.env` si hace falta para probar. **No** tiene permiso para leer ni tocar `/etc/sitios/cursosia.env` (se decidió el 29-dic-2026: ese archivo lo edita solo el dueño). Si algo depende de un valor de allí (por ejemplo, si ya está `EMAIL_HOST`), te lo pregunta.
- **El sitio** (gunicorn): `EnvironmentFile` de systemd le entrega las variables al arrancar. Debe ser legible solo por `root` (**no lo comprobé**: no tengo permiso de mirar ese archivo; compruébalo tú con `sudo ls -l /etc/sitios/cursosia.env`: debería decir `-rw-------` o `-rw-r-----` y no tener permisos para «otros»).
- **Nadie más:** las contraseñas de los usuarios no se guardan (solo su resumen cifrado) y los correos de recuperar contraseña no se guardan.

## Cómo se generan
- **`SECRET_KEY`:** `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`. Debe tener al menos 50 caracteres y no empezar con `django-insecure-` (la revisión `check --deploy` lo vigila: aviso W009).
- **Contraseña de la base:** larga y al azar (`openssl rand -base64 24`), distinta en cada equipo.
- **Nunca reutilices** una clave de tu computadora en el servidor ni al revés.

## Cómo se cambian (rotación)
### `SECRET_KEY` sin cerrar las sesiones (Django 6, `SECRET_KEY_FALLBACKS`)
1. Genera la clave nueva.
2. En el archivo de entorno del servidor: pon la **nueva** en `SECRET_KEY=` y la **vieja** en `SECRET_KEY_FALLBACKS=`.
3. Aplica: `sudo -n sitio actualizar cursosia main` (o reinicia el servicio).
4. Espera **2 semanas** (lo que dura una sesión, `SESSION_COOKIE_AGE`): después de eso ninguna sesión depende de la clave vieja. Entonces **borra** `SECRET_KEY_FALLBACKS`.
- **Lo que se comprobó** (`tests/test_seguridad.py`, con una sesión y un enlace de recuperar contraseña de verdad): con la clave vieja en `SECRET_KEY_FALLBACKS`, la sesión y los enlaces **siguen sirviendo**; sin ella, **todos quedan fuera** y los enlaces pendientes dejan de valer.
- Si la clave se filtró de verdad, **no** uses las de respaldo: cambia la clave y deja `SECRET_KEY_FALLBACKS` vacía. Cierra todas las sesiones, pero quien tenga la clave vieja ya no puede fabricar nada.

### Contraseña de la base
1. En PostgreSQL del servidor: `ALTER ROLE ... PASSWORD '...'` (con la contraseña nueva; no la pegues en el chat).
2. Actualiza `DB_PASSWORD` en el archivo de entorno y reinicia el sitio. Hay unos segundos de error entre el paso 1 y el 2: hazlo cuando casi nadie use el sitio.

### Contraseña del correo
Se cambia primero en el proveedor y luego en `EMAIL_HOST_PASSWORD`. Mientras tanto, los correos quedan «fallidos» y se reintentan desde el panel (etapa 47).

### Llave de las copias (age)
No se «rota» sin más: las copias viejas solo se abren con la llave vieja. Guarda la vieja mientras conserves esas copias.

## Si se filtra algo
1. **Cámbialo YA en su servicio** (arriba). Borrarlo de Git **no basta**: queda en el historial y en cualquier copia del repositorio.
2. Si fue la `SECRET_KEY` o la contraseña de la base: asume que los datos pudieron leerse y revisa el panel (usuarios nuevos, pedidos aprobados que no recuerdas, el historial de cambios).
3. Si el repositorio es público o lo fue: asume que el secreto ya lo vio un robot.
4. Anota qué se filtró, cuándo y qué cambiaste.

## Cómo se vigila que no se suban
- **`.gitignore`:** ignora `.env`, `.env.*` (menos `.env.example`), `*.pem`, `*.key`, `*.p12`, `*.dump`, `*.sql.gz`, `media/` y `db.sqlite3`.
- **`python comprobar_secretos.py`** (también como paso de `./verificar.sh`): revisa los archivos que Git sigue o que se subirían con el próximo `git add`. Con **`--historial`** revisa cada línea agregada en cualquier commit de cualquier rama.
  - Busca: claves privadas, llaves y tokens de servicios conocidos (AWS, GitHub, Slack, Google, Stripe, JWT, túneles de Cloudflare), claves `django-insecure-`, direcciones con usuario y contraseña, y asignaciones tipo `SECRET_KEY=valor` o `DB_PASSWORD=valor` con un valor real; y prohíbe archivos como `.env`, `.pem`, `.dump` o lo que haya en `media/`.
  - **Nunca imprime el valor encontrado**: solo archivo, línea, regla y cuántos caracteres tenía.
  - **Límites:** no detecta un secreto con un formato que no conoce ni uno en minúsculas con un nombre raro (los `password=` de minúsculas son las contraseñas de las pruebas, a propósito). Es una red de seguridad contra el descuido, no una auditoría.
- **Estado hoy (29-dic-2026):** los archivos y las 55 versiones del historial (`git log --all`) **no tienen secretos** (en todo el historial solo entró `.env.example`, con valores de ejemplo).

## Lo que esto NO resuelve
- No hay un gestor de secretos (Vault, etc.): el archivo de entorno de `root` es lo que hay, y es razonable para un servidor propio de un solo dueño.
- No hay rotación automática ni aviso de que una clave lleva años sin cambiarse.
- Las copias de seguridad cifradas con age se guardan en una carpeta del servidor y en GitHub (privado): si pierdes la llave privada, **pierdes las copias**.
