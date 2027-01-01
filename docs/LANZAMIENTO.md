# Abrir Cursosia al público: lista en orden y recorrido de ensayo (etapas 56 y 58)

Esta lista es **lo que te toca a ti**, en el orden que conviene. Lo mío (código, herramientas, pruebas) está hecho y probado en una máquina virtual; **nada de esto toca tu servidor real hasta que lo hagas tú**. Dentro del panel, **«Estado del sitio» (`/admin/estado/`) lleva esta lista viva** y te dice qué falta en cada momento.

## A. Dejar el servidor al día (media hora, con `sudo`)
Desde la carpeta `servidor-casa` de tu laptop (**no** desde `lms`):
```
cd ~/Documentos/PROYECTOS/servidor-casa
scp sitios/* servidor-casa:sitios/
ssh -t servidor-casa 'cd ~/sitios && sudo ./base.sh'
ssh -t servidor-casa 'sudo sitio dominio cursosia lms.yase.my --cloudflare'
ssh -t servidor-casa 'cd ~/sitios && sudo ./verificar.sh'      # debe terminar sin fallos
```
Eso activa la IP real del visitante, las copias cada 6 horas, el vigilante cada 5 minutos y los arreglos de nginx. Detalle: `docs/SERVIDOR.md`. **Y en GitHub:** deja la cuenta al día (*Settings → Billing and plans*): hoy está bloqueada por un problema de facturación y la revisión automática no puede correr (sección G). Después: **cambia la contraseña de `sudo` del servidor** (quedó escrita en el chat) y guarda **una copia de tu clave privada de age** fuera de la laptop (`docs/COPIAS.md`).

## B. Correo (una hora, y es lo más importante)
Sin correo, **quien olvide su contraseña no puede entrar** y tú no recibes aviso de los comprobantes nuevos. Hace falta un proveedor de SMTP (Gmail con «contraseña de aplicación», Brevo, etc.: **verifica sus límites actuales**). Con Gmail: activa la verificación en dos pasos y crea una «contraseña de aplicación» (16 letras) en la cuenta de Google; **nunca la escribas en un chat**.

**Camino fácil (sin editar archivos):** `configurar-correo.sh` te pide la contraseña sin mostrarla, **comprueba que el servidor de correo la acepte antes de guardar nada**, la guarda en `/etc/sitios/cursosia.env` (con copia de antes: `cursosia.env.antes`), pone `AVISOS_DE_ERRORES` y los avisos del vigilante a tu correo, reinicia el sitio y te manda un correo de prueba.
```
cd ~/Documentos/PROYECTOS/servidor-casa
scp sitios/configurar-correo.sh servidor-casa:sitios/
ssh -t servidor-casa 'cd ~/sitios && sudo ./configurar-correo.sh cursosia tu-correo@gmail.com'
```
Probado en una máquina virtual con un servidor de correo de mentira que exige contraseña: con una mala **no cambia nada**; con la buena guarda, reinicia, y el sitio manda correo con esa configuración. **No probado con Gmail de verdad** (solo que `smtp.gmail.com:587` acepta el cifrado con certificado verificado). Para otro proveedor: `--host servidor --puerto N` (y `--ssl` si usa el puerto 465).

**A mano (alternativa):** pon en `/etc/sitios/cursosia.env`: `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` (`docs/CORREOS.md`) y `AVISOS_DE_ERRORES=tu@correo.com`, reinicia con `sudo sitio actualizar cursosia` y luego `sudo ./configurar-aviso.sh tu@correo.com` (avisos del vigilante).

**Compruébalo de verdad:** en la página «Entrar» pide recuperar tu contraseña con tu correo y mira que llegue (y que no caiga en «no deseado»; para tu propio dominio hacen falta SPF, DKIM y DMARC).

## C. Cobro y textos (lo que más puede tardar)
1. **Ajustes del sitio → Cobro:** carga el QR, los datos de la transferencia, las instrucciones y la moneda.
2. **Textos legales:** completa los `[COMPLETAR]` de los cinco textos (titular, NIT, reembolsos…), **hazlos revisar por un abogado de tu país** y publícalos (`docs/LEGAL.md`). Sin eso, el registro pide aceptar términos que nadie puede leer. También hay que resolver si necesitas emitir facturas ante el SIN (consulta a un contador).
3. **Videos de los cursos de pago:** un video de YouTube no listado lo ve cualquiera que tenga el enlace. Si vas a cobrar por ellos, decide un servicio de video con enlaces protegidos (`docs/VIDEOS.md`, `python manage.py costo_videos`).
4. **Tu contenido:** cursos, lecciones, guías, precios. El primer curso real, con su guía en PDF.

## D. Avisos desde afuera (media hora)
Es lo único que avisa si el servidor entero se apaga (`docs/MONITOREO.md`, capa 1): un monitor sobre `https://lms.yase.my/salud/`, y la alerta de salud del túnel en Cloudflare. **Provoca una caída a propósito** y comprueba que te llega el aviso.

## E. Abrir el sitio
Hoy todo el sitio está detrás de **Cloudflare Access** (solo entras tú). Para abrirlo:
1. En Cloudflare Zero Trust, cambia la política: **público el sitio, pero `/admin/` sigue protegido** (una regla solo para esa ruta). **Si no, el panel quedaría expuesto a internet** sin más barrera que la contraseña.
2. Confirma **«Always Use HTTPS»** en Cloudflare.
3. Cuando todo el dominio `yase.my` vaya por HTTPS, sube `HSTS_SEGUNDOS` (`docs/SEGURIDAD.md`).
4. Abre **«Estado del sitio»** y confirma que no queda ninguna cosa obligatoria en «FALTA».

**Hecho el 1-ene-2027 (los puntos 1 y 2 de arriba):** el sitio `lms.yase.my` está abierto al público y `/admin/` sigue protegido. En Cloudflare Zero Trust (Aplicaciones) hay **tres** aplicaciones autoalojadas:
- **«Todos los subdominios (privado)»**, destino `*.yase.my`, política «Solo yo»: protege TODOS los demás subdominios de `yase.my` (otros sitios). **No se toca.**
- **«yase panel (admin)»**, destinos `lms.yase.my/admin` y `lms.yase.my/admin/*` (los dos: un comodín no cubre la ruta a secas), política «Solo yo».
- **«Cursosia (privado)»**, destino `lms.yase.my`, con **una sola política: «publico», acción Bypass, incluir «Todos»** (antes «Solo yo»). Gana la aplicación más específica: `/admin` lo maneja la del panel y el resto del dominio queda público.
**Para cerrar todo otra vez** (si algo sale mal): en «Cursosia (privado)» agregar la política existente «Solo yo» y quitar «publico». Tarda unos 20 segundos en tener efecto.
**Comprobado desde internet:** páginas públicas 200; `/admin`, `/admin/`, `/admin/login/` y `/admin/estado/` → 302 a Cloudflare Access; `/media/` 404; pedidos y lecciones → login; HTTP → HTTPS (301); `comprobar_sitio.py https://lms.yase.my` da 46 bien, 0 avisos y **3 «fallas» que son correctas con Cloudflare delante**: `/admin/` y `/admin/login/` ahora los intercepta Access (302 a `cloudflareaccess.com`, no al login de Django) y un Host no permitido lo corta Cloudflare con 403 (no 400). Contra el servidor directo (lo que hace `publicar.sh`) sigue en 0 fallas.
**Sin confirmar:** que el panel «Intentos» muestre la IP real del visitante tras un intento por el dominio público (se hizo uno con el usuario `prueba-claude-publico` desde 190.129.103.153: debe aparecer esa IP y no una de Cloudflare).

## F. Ensayo antes de invitar gente
**Primero con personas de confianza** (3 a 5), no con el público:
1. Haz tú mismo el camino completo **en un navegador**: crear cuenta, inscribirte en el curso gratis, ver una lección, comprar el de pago, subir un comprobante real, aprobarlo desde el panel y entrar al curso. **En el celular también.**
2. Comprueba que **llegaron los correos** (comprobante recibido, por revisar, pago aprobado).
3. Mira «Estado del sitio» y el correo de `sudo sitios-vigilante`.
4. Revisa el registro una vez: `ssh servidor-casa 'sudo journalctl -u sitio-cursosia -n 100'`.

### El recorrido automático: `recorrido_alumno.py`
Hace el camino del alumno por el sitio, **sin navegador**: registrarse, inscribirse gratis, ver su lección y marcarla, comprar un curso de pago, subir un comprobante y, con las credenciales del dueño, aprobar el pago y comprobar que entra al curso. Comprueba también **lo que no debe pasar**: otra persona no ve el pedido ni el comprobante (404), un anónimo no ve la lección ni el pedido, sin pago aprobado la lección del curso de pago no se abre.
```
CURSOSIA_DUENO=dueno CURSOSIA_DUENO_CLAVE=… python recorrido_alumno.py http://127.0.0.1:8080 --host lms-vm.test --https --crear-datos-de-prueba
```
**¡Crea datos!** Una cuenta de prueba, una inscripción y un pedido (un pedido protege a su alumno y a su curso: no se borran desde el panel). **Úsalo en una máquina de prueba. En el sitio real, solo si sabes qué dejas** (y las credenciales del dueño van por variables de entorno, nunca por la línea de comandos).

**Probado el 30-dic-2026** en la máquina virtual con nginx y gunicorn reales, tres veces: **31 bien, 0 avisos, 0 fallas** (29 bien con un aviso la primera vez, porque el curso de pago de prueba no tenía lecciones). Con un servidor de correo de mentira llegaron los tres correos del camino de compra (recibimos tu comprobante, comprobante por revisar, pago aprobado). Sus pruebas automáticas (`tests/test_recorrido_alumno.py`, 14) incluyen **fallas provocadas a propósito** (un descuido que deja ver pedidos ajenos, un comprobante que no es el que se subió): el recorrido las marca; y **20 mutaciones del propio guion se detectaron todas**.

**No hace:** mirar los correos por sí solo, ni lo que se ve en un navegador (diseño, celular), ni probar con Cloudflare real, ni medir carga.

## G. Revisión automática en GitHub (etapa 58)
`.github/workflows/pruebas.yml` corre `./verificar.sh` (Django, migraciones, secretos en los archivos **y en todo el historial**, y las pruebas) con PostgreSQL 17 y Python 3.13, en la nube de GitHub (gratis en un repositorio público). **No publica nada ni toca tu servidor:** solo dice si el cambio pasa.

**Estado honesto: NO se probó que funcione.** La primera ejecución (30-dic-2026) **no empezó**: GitHub respondió «*The job was not started because your account is locked due to a billing issue*». Es un problema de **facturación de tu cuenta de GitHub** (método de pago o límite de gasto), no del archivo. **Te toca a ti:** entra a GitHub → *Settings → Billing and plans* y deja la cuenta al día; después corre el flujo a mano (pestaña **Actions** → «Pruebas» → **Run workflow**) y mira que pase. Mientras tanto quedó **solo manual** (para no mandarte un correo de fallo en cada subida); cuando funcione, el propio archivo trae, comentado, el cambio para que corra solo en cada cambio a `main` y en cada propuesta. Sus valores de entorno son de mentira (hay una prueba que lo vigila). `publicar.sh` sigue siendo lo que publica, y sigue corriendo `./verificar.sh` en tu laptop antes.

## Lo que sigue pendiente aunque hagas todo esto
- Hay **un solo servidor en tu casa**: sin luz o sin internet, el sitio no está. Para cobrar conviene saberlo y, más adelante, evaluar un servidor en la nube.
- **El correo no se confirma al registrarse**: se pueden crear cuentas con correos ajenos.
- **Los pagos los aprueba una persona**, tú: depende de que revises a tiempo («Estado del sitio» te dice cuántos esperan y desde cuándo).
- Qué exige la ley boliviana (datos personales, reembolsos, facturación) **lo debe confirmar un abogado**: no lo pude comprobar.
