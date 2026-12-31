# Cómo sabes si el sitio está bien (etapa 55)

Hoy, si el sitio se cae o falla algo, **se entera primero un alumno**. Esta etapa pone cuatro capas, de afuera hacia adentro. Cada una cubre lo que la anterior no puede ver.

| Capa | Qué ve | Qué NO ve | Quién la pone |
|---|---|---|---|
| 1. **Monitor externo** sobre `/salud/` y el túnel de Cloudflare | Que el sitio **responde desde internet**, aunque el servidor entero esté apagado | Qué pasó por dentro | **Tú** (necesita una cuenta; abajo, paso a paso) |
| 2. **Vigilante del servidor** (`sitios-vigilante`, cada 5 min) | Servicios, que cada sitio responda, disco, memoria, edad de la copia, reinicios inesperados | Si el servidor está apagado o sin internet | `base.sh` lo instala; tú le dices a quién avisar |
| 3. **Aviso de errores 500** por correo | Un error dentro de la aplicación, con su traza | Un sitio caído del todo (no corre nada que avise) | Tú: `AVISOS_DE_ERRORES` |
| 4. **«Estado del sitio»** en el panel | Lo que necesita tu atención (comprobantes por revisar, correos fallidos, mensajes) y la lista de «antes de abrir al público» | Nada si el sitio está caído | Ya está |

**Ninguna capa de adentro puede avisar si el servidor está apagado** (pasó el 30-dic). Por eso la capa 1 es la que importa para dormir tranquilo.

## 1. `/salud/`: el «¿estás vivo?»
`GET https://tu-sitio/salud/` responde `200` y `{"estado": "ok"}` si el sitio atiende **y la base de datos contesta**; `503` y `{"estado": "falla"}` si no. No pide sesión, **no cuenta nada** (ni la versión, ni el error, ni el nombre de la base) y nunca se guarda en caché. Hace una sola consulta (`SELECT 1`). Lo usan los monitores externos y el propio vigilante.

### Poner un monitor externo (te toca a ti)
1. **El sitio hoy está detrás de Cloudflare Access**: un monitor externo no puede pasar y vería siempre la pantalla de acceso. Para que pueda mirar `/salud/` hay que agregar en Cloudflare Zero Trust una política de Access de tipo **Bypass** solo para la ruta `/salud/` (el resto sigue protegido). Cuando abras el sitio al público, esto ya no hace falta. *(No pude comprobar la pantalla exacta de Cloudflare: los nombres de los menús pueden variar.)*
2. **Un servicio de monitoreo** que pida `https://lms.yase.my/salud/` cada pocos minutos y te avise por correo o por el celular si no da 200 (UptimeRobot, Better Stack y otros tienen un plan gratuito; **verifica en su página los límites actuales**, no los comprobé). Pídele que busque el texto `"ok"` en la respuesta.
3. **Alerta del túnel en Cloudflare:** en el panel de Cloudflare, en las notificaciones, hay una alerta de salud de los túneles (*Tunnel health*): avisa cuando el túnel se desconecta. Es gratis y cubre el caso «el servidor se apagó o perdió internet». *(Ubicación exacta no comprobada.)*
4. **Prueba que sirve:** apaga el servicio a propósito (`sudo systemctl stop sitio-cursosia`) y comprueba que **te llega el aviso**; luego `start`. Un monitor que nunca avisó es un monitor que no sabes si funciona.

## 2. El vigilante del servidor: `sudo sitios-vigilante`
Corre solo cada 5 minutos (un temporizador de systemd, instalado por `base.sh`). **Revisa:**
- que **nginx, PostgreSQL y el túnel de Cloudflare** estén activos, y el servicio de cada sitio;
- que **cada sitio responda** (los Django, por `/salud/`: llega hasta la base de datos);
- el **disco** (aviso al 85 %), la **memoria** (aviso bajo 150 MB libres) y la **edad de la última copia** (aviso pasadas 26 horas);
- si el servidor **se reinició solo** desde la revisión anterior (se fue la luz).

**Cuándo avisa por correo:** cuando algo **empieza a fallar**, cuando se **recupera**, y con un **recordatorio cada 6 horas** mientras siga fallando. Nunca repite el mismo aviso cada 5 minutos. Si no se pudo mandar el correo, **lo reintenta en la próxima revisión**. Todo queda además en el registro (`journalctl -t sitios-vigilante`) y en `/var/lib/sitios/vigilante/ultimo.txt`.

**Activarlo (te toca a ti, una vez):** necesita que el sitio ya tenga su correo configurado (`EMAIL_HOST` y compañeros: `docs/CORREOS.md`). Después, en `servidor-casa/sitios`:
```
sudo ./configurar-aviso.sh tu@correo.com          # los avisos salen por el servidor de correo del sitio
sudo sitios-vigilante                              # a mano: muestra todo lo que revisa
```
Sin correo configurado, el vigilante igual revisa y deja todo en el registro; `sudo ./verificar.sh` te recuerda que falta. Los límites (`DISCO_MAX`, `MEMORIA_MIN_MB`, `HORAS_COPIA`, `RECORDATORIO_HORAS`) se cambian en `/etc/sitios/aviso.cfg`.

## 3. Aviso de errores 500: `AVISOS_DE_ERRORES`
En el archivo de entorno: `AVISOS_DE_ERRORES=tu@correo.com` (varios, separados por comas). Cada error 500 manda un correo con: cuándo, el método y la dirección (**sin** lo que va después del `?`, y con el enlace secreto de recuperar contraseña tapado), el **número** del usuario (nunca su nombre ni su correo), el tipo de error y su traza **sin los valores de las variables**.
- **No es el `AdminEmailHandler` de Django** (el que enseña el libro L6 cap. 15): ese manda el informe completo de la petición, con **las cookies de sesión** de quien tuvo el error.
- **No bloquea la respuesta:** el correo sale en otro hilo (con `EMAIL_TIMEOUT` de 10 segundos, un correo lento retrasaría la página de error).
- **No inunda tu bandeja:** un aviso cada 10 minutos por proceso, que dice cuántos errores se callaron en medio.
- Si el correo falla, el error **igual queda en el registro** del servidor. Nunca rompe lo que la persona hacía.

## 4. «Estado del sitio» en el panel
`/admin/estado/` (solo el dueño; el instructor recibe 403), con un resumen en la portada del panel:
- **Necesita tu atención:** comprobantes de pago por revisar (y desde hace cuánto: **«lleva más de 24 horas»** cuando ya preocupa), correos que fallaron con su último error, mensajes de contacto sin leer.
- **Cómo anda el sitio:** cuentas nuevas e inscripciones de la última semana, cursos publicados, intentos registrados en 24 horas por tipo.
- **Antes de abrir al público:** una lista de **14 cosas obligatorias** y 3 recomendadas, calculada en el momento: correo configurado, correo de contacto, QR y datos de transferencia cargados, los cinco textos legales publicados **y sin partes por completar**, un curso publicado, HTTPS declarado, IP del visitante conocida, depuración apagada y límite de intentos encendido. Cada una dice **«Listo»**, **«FALTA»** o **«Recomendado»**, y cómo se arregla lo que falta.
- **Nunca muestra el valor de un ajuste** (ni claves, ni contraseñas, ni correos): solo si está o no. Una prueba lo vigila con valores secretos de mentira.
- **No comprueba** que el correo llegue de verdad, que los textos los haya revisado un abogado, ni las copias de seguridad (esas se ven en el servidor, con `sudo ./verificar.sh`).

## Qué se probó (30-dic-2026, máquina virtual Debian 13 con nginx y gunicorn reales y los datos restaurados del sitio)
Las pruebas automáticas (`tests/test_salud.py`, `test_avisos.py`, `test_estado.py`; 98 mutaciones detectadas tras reforzar las pruebas) cubren la lógica. En la máquina virtual se probó **con fallos de verdad**, con un servidor de correo de mentira que guarda cada correo:

| Qué se provocó | Qué pasó |
|---|---|
| El sitio con el código viejo (sin `/salud/`) | El vigilante lo marcó: «`/salud/` dio 404» |
| Se tumbó **PostgreSQL** | `/salud/` → 503, las páginas → 500; **llegó el correo del error 500** (con su traza), el vigilante mandó **un** aviso de fallo, la segunda revisión **no repitió**, y al volver mandó «RECUPERADO» |
| Se tumbó **solo el clúster** de PostgreSQL (`postgresql@17-main`), dejando «activo» el servicio envoltorio `postgresql` | El vigilante lo detectó (mira `pg_isready`, no el envoltorio) |
| Se tumbó el servicio del sitio | Fallo del servicio y de la web (502); recuperación avisada |
| Disco, memoria y edad de la copia por encima de su límite (con variables de entorno) | Un aviso de fallo y uno de recuperación por cada uno |
| **El servidor de correo caído** y el sitio caído | «NO se pudo mandar el aviso… se reintenta»; en cuanto volvió el correo salió **un solo** aviso (no se perdió ni se duplicó) |
| **Reinicio real de la máquina** | Los servicios volvieron solos; el vigilante avisó «el servidor se reinició» una sola vez |
| Un error 500 con una cookie de sesión y una dirección con `?t=CLAVE…&correo=…` | El correo dice el pedido **sin** lo que va después del `?`, y **ninguna** de las cookies ni los datos aparece |
| `/admin/estado/` con los datos reales | Muestra el comprobante pendiente «hace 1 hora» y 7 cosas por hacer; no aparece ningún ajuste |

**Dos defectos que esa prueba encontró (y se corrigieron):**
1. **El aviso de error 500 fallaba justo cuando la base de datos se caía.** Para decir «quién era el usuario» se consulta la sesión, que está **en la base de datos**: con la base caída, ese mismo error rompía el manejador y **no salía ningún correo**. Las pruebas automáticas no lo veían porque ahí la base funciona. Ahora dice «no se pudo saber» y el aviso sale igual (y el asunto dice el código real: 500 o 503).
2. **El vigilante miraba el servicio `postgresql`**, un envoltorio que en Debian puede seguir «activo» con el clúster caído. Ahora mira si PostgreSQL **acepta conexiones** (`pg_isready`), igual que `verificar.sh`.

**El correo de aviso de error sale una vez por proceso de gunicorn** (hay 2): con la base caída llegaron dos avisos, uno por cada uno.

## Lo que esto NO hace
- **No avisa si el servidor entero está apagado o sin internet**: eso solo lo puede ver un monitor desde afuera (capa 1).
- **No hay un tablero histórico** (gráficos de uso, tiempos de respuesta): solo avisos y el estado de ahora.
- **No vigila la calidad de los pagos ni el contenido**, solo que el sitio ande.
- **Los correos de aviso dependen del servidor de correo** del sitio: si ese falla, el vigilante lo dice en el registro, pero no puede mandarte nada.
- El **registro del servidor** (`journalctl`) lo lees tú; yo no puedo verlo.
