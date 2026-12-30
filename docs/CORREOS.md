# Los correos del sitio (etapa 47)

El sitio manda correos en dos situaciones: **avisos** (pagos y mensajes de contacto) y **recuperar la contraseña**. Todo es texto plano, en español.

## Qué correos salen
| Cuándo | A quién | Qué dice |
|---|---|---|
| El alumno sube su comprobante | El alumno | «Recibimos tu comprobante», con el código del pedido y el enlace a su pedido |
| El alumno sube su comprobante | El dueño | «Comprobante por revisar», con el enlace a la ficha del pedido en el panel |
| El dueño aprueba el pago | El alumno | «Tu pago fue aprobado», con el enlace al curso |
| El dueño rechaza el comprobante | El alumno | «No pudimos aprobar tu comprobante», con el **motivo** y el enlace para subir otro |
| Alguien escribe en la página de contacto | El dueño | El mensaje; al pulsar «Responder», se contesta **directo a quien escribió** |
| La persona pide recuperar su contraseña | La persona | Un enlace que sirve una sola vez y **vale 1 hora** |

**A quién le llegan los avisos del dueño:** al *correo de contacto* de Ajustes del sitio; si está vacío, a los correos de los superusuarios activos (sin repetir). Si no hay ninguno, no se manda nada y no pasa nada.

**Aprobar o rechazar dos veces no manda dos correos:** el aviso sale solo la vez que el estado SÍ cambió.

## Lo que configura el dueño (Ajustes del sitio → «Correos»)
- **Enviar avisos por correo:** un interruptor que pausa todos los avisos de arriba. La **recuperación de contraseña no depende de él** (es una función de seguridad).
- **Firma de los correos:** el texto del final de los correos que reciben los alumnos y del correo de recuperar contraseña.
- El **nombre del remitente** es el nombre del sitio; la **dirección** sale del `.env` (`DEFAULT_FROM_EMAIL`).

El texto completo de cada correo vive en el código (`paginas/correos.py` y `cuentas/templates/cuentas/correo_recuperar*.txt`); el dueño no lo edita desde el panel.

## El servidor de correo (variables del entorno)
Están en `.env.example`, sin valores. **Sin `EMAIL_HOST` los correos NO se envían: salen escritos en la terminal** (backend de consola), que es lo que se usa en tu computadora y lo que prueba «correos en la consola».

```
EMAIL_HOST=smtp.ejemplo.com      # el servidor SMTP de tu proveedor
EMAIL_PORT=587
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...          # SECRETO: solo en el .env o en /etc/sitios/cursosia.env, nunca en Git
EMAIL_USE_TLS=True               # con SSL (puerto 465): EMAIL_USE_SSL=True; no pueden ser los dos
EMAIL_TIMEOUT=10
DEFAULT_FROM_EMAIL=avisos@tu-dominio.com
```
- **TLS o SSL, no los dos.** Si pones `EMAIL_USE_SSL=True`, el TLS se apaga solo.
- **`EMAIL_TIMEOUT=10`:** Django, por defecto, espera **sin límite**; un servidor de correo colgado dejaría a gunicorn esperando. Con 10 segundos se rinde y el correo queda como «falló».
- **El remitente** debe ser una dirección que tu proveedor te deje usar. Con Gmail, el libro (L6 cap. 10) cuenta que hoy hace falta una *contraseña de aplicación* (con verificación en dos pasos); esa política cambia, así que compruébala en tu cuenta. Con tu propio dominio hay que configurar SPF, DKIM y DMARC en el DNS, o los correos terminarán en «no deseado».

**En el servidor:** el archivo de entorno es `/etc/sitios/cursosia.env` y lo editas tú (yo no tengo permiso). Después, `sudo -n sitio actualizar cursosia main` o reiniciar el servicio. **Mientras no pongas `EMAIL_HOST` allí, el servidor escribe los correos en el registro (`journald`), incluidos los enlaces de recuperar contraseña, y no llega nada a nadie.**

## Cuando el correo falla
Un servidor de correo caído **nunca** rompe lo que la persona estaba haciendo: aprobar un pago, subir un comprobante o enviar el formulario de contacto funcionan igual. El correo queda registrado como **«Falló»**, con su error y su número de intentos.
- **Panel → «Correos enviados»** (solo el dueño): la lista, con filtros por estado y tipo; en cada uno, el error. Se marcan los fallidos y la acción **«Reintentar los correos que fallaron»**. Un correo ya enviado **no se reenvía** (ni con el botón ni a mano).
- Los correos se envían **después de que la operación se confirme**: si aprobar un pago se deshace por un error, no sale ningún correo que diga que se aprobó.
- El registro guarda el destinatario, el asunto y el cuerpo (hace falta para reintentar): son datos de personas. Se pueden borrar desde el panel. **No hay borrado automático** (limitación de esta etapa).
- **Los correos de recuperar contraseña NO se guardan:** llevan un enlace secreto.

## Recuperar la contraseña
- **«¿Olvidaste tu contraseña?»** en la página de entrar → `/recuperar/` (pide el correo) → «Revisa tu correo» → el enlace del correo → elegir la contraseña nueva (con las reglas de siempre) → «Listo». Son las vistas de Django con plantillas en español.
- **No revela qué correos tienen cuenta:** la respuesta es la misma exista o no (y no se manda nada si no existe, o si la cuenta está desactivada).
- **El enlace sirve una sola vez y vale 1 hora** (Django: 3 días). Al abrirlo, Django lo cambia por una dirección sin el código, para que no viaje en la cabecera «Referer».
- Las páginas no se indexan (`noindex`) y `robots.txt` no las recorre.
- **Un `Host` falso** (un pedido que dice ser de otro dominio) da 400 y no manda nada: el enlace del correo se arma con el dominio del pedido, y `ALLOWED_HOSTS` solo deja pasar los nuestros.

## Cómo está hecho
- `paginas/correos.py`: `preparar` guarda el correo y lo envía con `transaction.on_commit`; `enviar` lo bloquea (`select_for_update`), lo manda y anota el resultado; `reintentar`; y los `avisar_*`. Funciones sueltas.
- `CorreoSaliente` y los campos `avisos_por_correo` y `firma_correos` de `AjustesSitio` (migración `paginas/0010`).
- Los servicios de `cursos/pagos.py` reciben `base=` (la dirección del sitio, que sale de `SITIO_URL` o del pedido en curso): sin ella, el correo no lleva enlaces (un enlace sin dirección no le sirve a nadie).
- Se envía **dentro del pedido web**: cada envío espera como máximo `EMAIL_TIMEOUT`. No hay cola ni trabajador aparte (Celery, que usa el libro L5 cap. 8, pide un intermediario como RabbitMQ o Redis): se prefirió no sumar servicios al servidor. Con poco tráfico basta; si algún día hay muchos envíos, se cambia `preparar`.
- Se envían con argumentos con nombre (en Django 6.0 `fail_silently` y los demás ya no van en posición). Los asuntos y el remitente pasan por `una_linea`: Django no deja saltos de línea en los encabezados y lanzaría `ValueError` (inyección de cabeceras); un nombre con un salto de línea no rompe el envío.

## Lo que dicen los libros, y lo que no
- **L5 cap. 2** («Sending emails with Django»): los ajustes `EMAIL_*`, `DEFAULT_FROM_EMAIL`, el backend de consola, `send_mail` y el cambio de Django 6.0. **L5 cap. 8:** el correo de «pedido creado» con Celery (no se siguió: ver arriba). **L5 cap. 4:** las vistas de restablecer contraseña. **L6 cap. 10:** la configuración SMTP, `python-decouple` para no escribir la clave en el código, y las contraseñas de aplicación de Gmail. **L6 cap. 15:** `ADMINS`/`mail_admins` (los errores 500 por correo): no se usó, los errores van a `journald`.
- **Documentación de Django 6.0** (leída por un agente; `SERVER_EMAIL` solo por resumen): `ValueError` por saltos de línea en encabezados, `EMAIL_TIMEOUT` sin límite por defecto, qué hace `PasswordResetView` (no revela si el correo existe; advierte de un ataque de temporización) y `mail.outbox` con `captureOnCommitCallbacks` para probar.
- **Lo que los libros no dicen** y se comprobó en la práctica: un `Host` falso, el vencimiento exacto del enlace (a los 59 minutos sirve; a los 61, no), que el correo de recuperar contraseña se escribiera con `&` sin escapar, y el comportamiento con el servidor de correo caído.

## Lo que se probó de verdad (29-dic-2026)
Con un servidor SMTP **real pero local** (`aiosmtpd`, fuera del proyecto) y el sitio en Chrome:
- Los correos de comprobante recibido, comprobante por revisar, pago aprobado y mensaje de contacto **llegaron por SMTP** con el remitente «Cursosia <dirección>», el `Reply-To` correcto, los enlaces a este sitio y la firma.
- **Recuperar contraseña de punta a punta:** el correo llegó, el enlace llevó al formulario (con el código escondido de la dirección), la contraseña nueva sirvió para entrar y el mismo enlace, usado otra vez, dijo «Este enlace ya no sirve».
- **Con el servidor de correo apagado:** la persona vio «Gracias, recibimos tu mensaje» igual; el correo quedó como «Falló» en el panel; al encender el servidor, la acción «Reintentar» lo mandó (2 intentos) y llegó con su `Reply-To`.
- **Con un servidor que acepta la conexión y no responde:** el envío se rindió a los **10,0 segundos** y dejó el correo como «fallido» (sin `EMAIL_TIMEOUT`, Django espera sin límite).
- **Hallazgo:** el primer correo decía «49.00 Bs» y el sitio «49,00 Bs»; ahora los dos usan coma decimal.
- **Hallazgo de las mutaciones:** si el destinatario estaba vacío, `send()` devolvía 0 sin mandar nada y el correo quedaba marcado como «enviado»; ahora queda «fallido».

## Lo que esto NO hace
- **No verifica que el correo sea de la persona** (no hay confirmación al registrarse).
- **Limita los pedidos de recuperar la contraseña (etapa 50):** 3 por correo y 10 por IP cada hora; al pasarse no se manda nada y la respuesta es la misma de siempre. Ver `docs/SEGURIDAD.md`.
- **No envía correo de bienvenida ni recordatorios.**
- **No probó un proveedor real** (Gmail, SendGrid, SES…): ni su bandeja de entrada, ni SPF/DKIM/DMARC, ni si los correos caen en «no deseado».
- **No tiene cola:** si el servidor de correo es lento, ese pedido espera hasta `EMAIL_TIMEOUT`.
