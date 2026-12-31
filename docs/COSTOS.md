# Cuánto cuesta tener Cursosia (etapa 57)

Precios leídos de las **páginas oficiales el 30-dic-2026** (los de video, también el 28-dic). Los precios cambian: **antes de decidir, vuelve a mirar la página**. Varias páginas escriben solo «$» sin decir «USD»; aquí se respeta lo que dicen. Lo que **no** pude comprobar está marcado.

## 1. Lo que no cuesta (verificado)
| Qué | Cuánto | Fuente |
|---|---|---|
| **Cloudflare Zero Trust** (Access y el conector del túnel) | Plan gratis: **$0 «forever», hasta 50 usuarios**. El conector (túneles) aparece «Included» en el plan gratis (que sea gratis se deduce de que el plan es $0: la página no usa el nombre «Cloudflare Tunnel») | cloudflare.com/plans/zero-trust-services |
| **GitHub** (el código y las copias cifradas) | Repositorio **público**: GitHub Actions gratis. **Privado** (plan Free): crédito de **$12 al mes** de cómputo (~2.000 minutos en Linux de 2 núcleos, cuenta mía, a $0,006/min) | docs.github.com, facturación de Actions |
| **Cobro por QR o transferencia** (lo que hace el sitio hoy) | **$0 de comisión**: no hay pasarela. A cambio, los pagos los aprueba una persona | — |
| **Copias** (disco del servidor + tu laptop + un repositorio privado cifrado) | $0 mientras pesen poco (hoy ~0,5 MB por copia) | — |
| **Software** (Django, PostgreSQL, nginx, gunicorn, age) | $0 (código abierto) | — |

*El límite de 50 usuarios de Access importa poco: cuando abras el sitio, Access solo protegerá `/admin/` (tú y tus instructores), no a los alumnos.*

## 2. Lo que ya pagas aunque no lo veas en esta lista
- **Electricidad del servidor.** La cuenta: `vatios × 24 × 30 ÷ 1000 × tu tarifa por kWh`. **Mide tu equipo con un vatímetro**: como ejemplo, un equipo que consuma **40 W** gasta 28,8 kWh al mes. **No tengo tu tarifa de luz: pon la tuya.** El disco del servidor es viejo (20.950 horas de uso, `verificar.sh` lo vigila).
- **Internet de casa.** Ya lo pagas. Importa la velocidad de **subida**: cada alumno que ve un video desde tu casa usa unos 5 Mbps de subida (`python manage.py costo_videos` lo calcula). Por eso, mientras los videos estén en YouTube, no pasan por tu conexión.
- **El dominio.** No sé qué pagas por `yase.my` ni quién lo administra: **no lo comprobé**.
- **Un respaldo de energía (UPS)**, opcional: el 30-dic el servidor estuvo apagado. **No verifiqué precios.**

## 3. Correo (necesario: sin él nadie recupera su contraseña)
Cursosia manda poco: unos **3 correos por compra** (comprobante recibido, comprobante por revisar, pago aprobado) más los de recuperar contraseña y contacto.
| Opción | Qué leí |
|---|---|
| **Gmail con «contraseña de aplicación»** | Exige verificación en dos pasos. Google dice que esas contraseñas **«no se recomiendan y son innecesarias en la mayoría de los casos»**. El límite de envío por día de una cuenta personal **no lo encontré** en las páginas que leí; para Google Workspace aparecen 2.000 al día por usuario (de un resumen automático, no de texto literal: verifícalo) |
| **Amazon SES** | **$0,10 por 1.000 correos** (sin plan). No hay un nivel gratis mensual; los clientes nuevos de AWS reciben hasta **$200 en créditos** de prueba. Ejemplo mío: 1.000 compras al mes ≈ 3.000 correos ≈ **$0,30** |
| **Brevo** | **No pude leer su página de precios** (devolvió vacía): mira brevo.com/pricing |
Mailgun no se leyó. **Importante para cualquiera:** hay que configurar **SPF, DKIM y DMARC** en el DNS de tu dominio o los correos caen en «no deseado» (`docs/CORREOS.md`).

## 4. Videos (lo único que puede costar de verdad)
- **Cursos gratis: YouTube, $0.** Los videos de los cursos de **pago** no se deberían poner ahí (`docs/VIDEOS.md`: las políticas de YouTube y el enlace sin protección).
- **Cursos de pago, con enlaces protegidos:**
  - **Cloudflare Stream:** **$5 al mes por cada 1.000 minutos** de video guardado y **$1 por cada 1.000 minutos vistos**. Subir y codificar es gratis. **No aparece un cargo mínimo mensual.**
  - **Bunny Stream:** almacenamiento **desde $0,01 por GB**, entrega **«desde $0,005 por GB»** según la página (el precio real **depende de la región**: el comando usa los valores por región leídos el 28-dic), y **un mínimo de $1 al mes**.
- **Ejemplos** de `python manage.py costo_videos` (curso de **300 minutos**, video de **5 Mbps**, alumnos en **Sudamérica**), por mes:

| Alumnos al mes | Cada uno ve | Cloudflare Stream | Bunny Stream (Sudamérica) |
|---|---|---|---|
| 20 | 300 min (todo) | **$11,00** | $10,24 |
| 100 | 300 min (todo) | **$35,00** | $50,74 |
| 500 | 150 min (la mitad) | **$80,00** | $126,67 |

  A estas cantidades **Cloudflare Stream sale más barato** (el reparto en Sudamérica de Bunny es más caro que en Europa y Norteamérica). **Cambia con el tipo de video**: míralo con `ffprobe` y corre el comando con tus números.
- **Servidor propio** (los videos desde tu casa): $0 de servicio, pero tu internet debe **subir** 5 Mbps por alumno a la vez, y no hay protección contra descargas. Con unos pocos alumnos a la vez puede servir; con más, no.

## 5. Tres escenarios de costo mensual (orientativos)
| Escenario | Qué incluye | Costo |
|---|---|---|
| **Arranque** | Cursos gratis en YouTube, cobro por QR, correo con Gmail, servidor en casa | **$0 de servicios** + tu electricidad + tu dominio |
| **Con cursos de pago** | Lo anterior + video protegido en Cloudflare Stream (curso de 300 min, 20 a 100 alumnos al mes) + correo con SES | **~$11 a $35** de video + **< $1** de correo |
| **Servidor en la nube** | Cambiar la PC de casa por un VPS | **No verifiqué precios.** Habría que evaluarlo si el servidor de casa se queda corto o la caída del 30-dic te preocupa para cobrar |

## 6. Lo que NO verifiqué
- Tu tarifa de luz, el consumo real de tu equipo y lo que pagas por el dominio.
- Precios de un VPS, de una pasarela de pagos con tarjeta y de un UPS.
- El límite de envío de una cuenta personal de Gmail, y los planes de Brevo y de Mailgun.
- Si Cloudflare cobra algo por el túnel fuera del plan gratis (la página no lo dice con esas palabras).
