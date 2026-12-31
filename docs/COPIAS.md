# Copias de seguridad y cómo restaurar de verdad (etapa 54)

Una copia que nunca se restauró **no es una copia: es una esperanza**. Esta etapa prueba, con datos reales y un «servidor destruido», que lo copiado se puede restaurar y que lo restaurado es lo mismo. Las herramientas están en `servidor-casa` (fuera de este repositorio); aquí está lo que el LMS necesita saber.

## Qué se copia y dónde queda
| Qué | Cómo | Dónde |
|---|---|---|
| La **base de datos** de cada sitio | `pg_dump -Fc` (copia consistente aunque el sitio esté en uso; no bloquea a nadie) | dentro de la copia: `<sitio>/base.dump` |
| Los **archivos subidos** (guías PDF y EPUB, comprobantes de pago, QR de cobro, logo) | `tar` de `media/` | `<sitio>/datos.tar.gz` |
| Las **claves** del sitio (`SECRET_KEY`, contraseña de la base, correo…) y su **configuración** | copia de `/etc/sitios/<sitio>.env` y `.conf` | `<sitio>/claves.env` y `<sitio>/sitio.conf` |
| Un **manifiesto** | huella (sha256) de la base y de los archivos, nº de archivos y filas de cada tabla | `<sitio>/MANIFIESTO.txt` |

- **Cada 6 horas** (00:15, 06:15, 12:15 y 18:15, más hasta 10 minutos al azar). Antes era una vez por noche: se podían perder hasta 24 horas de datos (pagos aprobados, comprobantes). Hoy cada copia pesa ~0,5 MB.
- **En el servidor:** `/var/backups/sitios/servidor_<fecha>.tar` (solo root; 14 días). Una copia **nunca pisa a otra**.
- **Cifrada (age):** `~/respaldos-cifrados/servidor_<fecha>.tar.age` (30 días). La laptop las baja a `~/respaldos-servidor-casa/` y sube las últimas **28** (7 días) a un repositorio **privado** de GitHub, **ya cifradas** (el guion se niega a subir algo que no sea age).
- **Las copias contienen secretos** (las claves del sitio y los comprobantes de pago): por eso la copia que sale del servidor va cifrada, y la que queda en el servidor solo la lee root.

## Cuánto se puede perder
**Hasta lo que pasó desde la última copia: 6 horas** (con el horario de arriba). `pg_dump` refleja la base «en el momento en que empezó» (documentación de PostgreSQL): lo posterior no está. Bajar de ahí exige **copia continua (WAL/PITR)**, que permite volver a cualquier instante pero es mucho más compleja y pide más almacenamiento; **no se hizo** (para este tamaño no hace falta).

## Comprobar que las copias sirven: `sudo sitios-simulacro [copia.tar]`
Por cada sitio de la copia (la última, o la que le indiques):
1. Las **huellas** de la base y de los archivos coinciden con el manifiesto (la copia no se dañó).
2. La base se **restaura en una base temporal** sin errores, y **cada tabla tiene las filas que tenía al copiar** (el manifiesto guarda las filas antes y después del volcado: lo restaurado debe quedar entre las dos).
3. Los archivos subidos se **descomprimen** y son tantos como dice el manifiesto.
4. Trae las claves y la configuración.

Termina con **1** si algo falla. **Probado con copias dañadas a propósito** (30-dic-2026): un solo byte cambiado en la base → «NO coincide con la huella» (sin la huella, esa copia se habría restaurado en silencio); el archivo de lo subido cortado → falla; un manifiesto que miente sobre las filas → «se copiaron entre 99 y 99 filas y se restauraron 1». Las tres con salida 1. También encontró un resto mío (un sitio de prueba sin claves) y lo marcó como fallo.

**Aviso de copias atrasadas:** `sudo ./verificar.sh` (en `servidor-casa/sitios`) falla si la última copia, **o la última cifrada**, tiene más de 26 horas (se mira *antes* de hacer una nueva; si no, siempre pasaría). Está pensado para que lo mires de vez en cuando: **no hay un aviso automático**.

## Restaurar: `sudo sitio restaurar <sitio> <copia.tar> [--sin-archivos]`
Primero **comprueba la copia contra su manifiesto (antes de tocar nada)**: si no coincide, para y no cambia nada.
- **Si el sitio no existe** (servidor nuevo): lo crea desde la copia con **las mismas claves, el mismo dominio y la misma versión del código** (lo que decía su configuración), restaura la base y los archivos y lo despliega.
- **Si el sitio ya existe:** pide **escribir el nombre** para confirmar, hace una copia nueva, **reemplaza la base** y **aparta lo que había en `media/`** (`media.previo-<fecha>`). Se conservan las claves actuales.
- Al final **compara lo restaurado con el manifiesto** (filas de cada tabla y nº de archivos) y avisa si algo no coincide.
- `--sin-archivos` restaura solo la base. Solo para sitios **Django**.

### Si el servidor muere: paso a paso
1. **Servidor nuevo** con Debian 13. En `servidor-casa/sitios`: `sudo ./base.sh`. Si hay túnel de Cloudflare: `sudo ./tunel.sh` (te pide el token del túnel: **no está en las copias**).
2. **En tu laptop**, descifra la copia más reciente de `~/respaldos-servidor-casa/` (o la de GitHub) con tu clave privada: `laptop/abrir-respaldo.sh <archivo.tar.age> --tar`. Si no descifra, **no deja nada a medias** y sale con error.
3. Súbela al servidor: `scp <archivo.tar> servidor-casa:`.
4. `sudo sitio restaurar cursosia ~/<archivo.tar>`
5. `sudo ./verificar.sh` (al terminar, `sitio restaurar` ya hizo una copia del sitio restaurado) y `python comprobar_sitio.py http://<servidor> --host lms.yase.my --https` desde tu laptop.
6. **Borra el `.tar` descifrado** (tiene tus claves y los comprobantes) en el servidor y en la laptop.

## Qué se probó: el desastre completo (30-dic-2026)
En una máquina virtual con nginx y gunicorn reales y **datos reales** del LMS: dos usuarios (el dueño y una alumna), un curso con una **guía PDF subida**, un pedido con un **comprobante** subido, un **QR** de cobro, y una sesión de la alumna iniciada.
1. Copia, **cifrada con age** (clave generada para la prueba), traída a la laptop.
2. **Se destruyó la máquina virtual entera** y se creó otra desde cero: sin `/etc/sitios`, sin la herramienta `sitio`.
3. `base.sh`, descifrar en la laptop, `sitio restaurar`.
4. **Resultado**, comparado con lo registrado antes de destruir la máquina:

| Comprobación | Resultado |
|---|---|
| Huella de la base y de los archivos contra el manifiesto, **antes de tocar nada** | coinciden |
| Las 20 tablas con datos, fila por fila | **idénticas** |
| Los 5 archivos subidos (guía PDF, comprobante, QR…), huella por huella y ruta por ruta | **idénticos** |
| La guía PDF que baja la alumna; el comprobante y el QR que ve el dueño | **mismos bytes**, código 200 |
| La sesión de la alumna, iniciada en el servidor **destruido** | **sigue valiendo** en el nuevo (200); una inventada, no (302): la copia lleva la misma `SECRET_KEY` |
| La alumna y el dueño entran con sus contraseñas | sí |
| `comprobar_sitio.py` contra el sitio restaurado | **50 bien, 0 avisos, 0 fallas** |
| `verificar.sh` del servidor (tras la primera copia) | **27 bien, 0 con fallo** |

**Restaurar sobre un sitio que ya existe** (con un usuario y un archivo de más a propósito): la confirmación equivocada no cambió nada; la correcta devolvió la base (3 usuarios → 2), apartó el archivo de más en `media.previo-…` y dejó los 5 archivos de la copia.

**Casos de error probados:** una copia con **un solo byte cambiado** («NO coincide con la huella… No se cambió nada», y la base quedó intacta), un sitio que no está en la copia, un archivo cifrado (`.age`) en vez de `.tar`, falta de copia, opción desconocida, y la clave de age **equivocada** (no descifra, no deja archivos a medias y sale con error).

### Defectos que la prueba encontró (y se corrigieron)
1. **`base.sh` no dejaba la regla que rechaza dominios desconocidos en un Debian recién instalado.** Confundía el sitio `default` que trae el paquete de nginx con «una instalación antigua» y quitaba su propia regla: un dominio cualquiera llegaba a un sitio real. Solo se notaba ejecutándolo **dos veces** (por eso se me escapó en la etapa 52). Ahora, desde un estado de Debian nuevo, **una** ejecución basta (un dominio desconocido: conexión cortada).
2. La limpieza de la carpeta temporal de `sitio restaurar` fallaba al salir (`W: parameter null or not set`).
3. `laptop/abrir-respaldo.sh --tar` dejaba un `.tar` **vacío** si la clave era equivocada, y la vez siguiente decía «ya existe». Ahora borra lo parcial y sale con error.
4. Un servidor recién restaurado **no tenía ninguna copia** hasta la primera del horario (y `verificar.sh` lo marcaba). Ahora `sitio restaurar` hace una copia al terminar.
5. Un sitio de prueba sin claves (un resto mío) pasaba inadvertido; el simulacro nuevo lo marcó.

## Lo que esto NO hace
- **No restaura el túnel de Cloudflare ni su configuración de acceso** (token, Cloudflare Access): son del panel de Cloudflare.
- **No copia** el registro del servidor, la configuración de nginx (la regenera `base.sh`) ni tu **clave privada de age**.
- **Si pierdes la clave privada de age, todas las copias cifradas quedan inservibles.** El README de age no dice qué pasa en ese caso; por cómo funciona la cifrado con clave pública, sin la privada no se pueden abrir. **Guarda una copia aparte (papel o memoria USB).** Eso solo lo puedes hacer tú.
- La base y los archivos se copian en **momentos ligeramente distintos** (segundos): un archivo subido justo en ese instante puede quedar sin su fila, o al revés. Es raro y no rompe el sitio.
- La restauración de una base necesita **la misma versión de PostgreSQL o una más nueva** (la documentación de PostgreSQL: la salida de `pg_dump` carga en versiones iguales o nuevas, no está garantizado en una más vieja).
- No se probó con tu hardware real ni con Cloudflare.
