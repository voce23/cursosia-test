# Comprar un curso de pago: pedido, QR o transferencia, comprobante y aprobación (etapas 45 y 46)

Un curso de pago ya no se inscribe a mano: la persona lo **compra**. Paga por fuera (con el QR o por transferencia), **sube la foto o el PDF de su comprobante** y el dueño lo revisa. La plataforma no habla con ningún banco: **una persona compara el comprobante con su cuenta**.

## El recorrido del alumno
1. En la página de un curso de pago (con sesión iniciada) pulsa **«Comprar este curso · 49,00 Bs»**. Es un formulario con POST: un enlace normal no crea nada. Sin sesión, el botón lleva a entrar y vuelve al curso.
2. Se crea un **pedido** y lo lleva a `/pedidos/<n>/`: el monto, el **código** (`PED-000123`) que debe escribir en el detalle o glosa del pago, las instrucciones, el **QR** y los **datos de la transferencia**.
3. Paga, y en la misma página **sube su comprobante** (PNG, JPG, WebP o PDF, hasta 5 MB). El pedido queda **«Comprobante en revisión»**. Si se equivocó de archivo, puede subir otro (el anterior se borra del disco).
4. Su pedido aparece en **«Mi cuenta» → «Mis pedidos»** con su estado, para volver a él cuando quiera.

Pulsar «Comprar» dos veces no duplica nada: devuelve el pedido que ya estaba abierto (y la base lo garantiza aunque dos pedidos lleguen a la vez).

## Los estados de un pedido
| Estado | Qué significa | ¿Se puede subir comprobante? |
|---|---|---|
| Esperando el comprobante (`pendiente`) | Recién creado | Sí |
| Comprobante en revisión (`en_revision`) | Subió un comprobante | Sí (para corregir) |
| Rechazado (`rechazado`) | El dueño no lo aprobó y dejó un motivo | Sí (vuelve a revisión) |
| Aprobado (`aprobado`) | Pagó: queda inscrito | No |

Una persona no puede tener **dos pedidos sin resolver del mismo curso** (restricción única parcial en la base: los aprobados no cuentan). Después de uno aprobado, comprar de nuevo crea un pedido nuevo.

## Lo que configura el dueño (sin tocar código)
En **Ajustes del sitio → «Cobro: QR y transferencia»**:
- **Moneda:** solo el nombre que sale junto al precio («Bs», «USD»…). No se convierte nada.
- **Instrucciones de pago:** qué debe hacer el alumno. Texto normal.
- **QR de cobro:** imagen PNG, JPG o WebP de hasta 2 MB y 3000 px. Un SVG no se acepta (puede llevar scripts).
- **Datos para la transferencia:** banco, cuenta, titular. Texto normal.

Todo texto se escapa: si alguien escribe HTML, se ve como texto, no se ejecuta. El aviso de los cursos de pago (etapa 39) sigue editable; la migración `paginas/0009` lo cambia al texto nuevo **solo si seguía siendo el de siempre** (si el dueño ya lo había escrito a su manera, no se toca).

**El QR y los datos de la cuenta los carga el dueño: el proyecto no trae ninguno.** Mientras estén vacíos, el pedido avisa «Todavía no están cargados los datos de pago» y manda a la página de contacto.

## Quién ve qué
| Quién | Pedido | Comprobante | QR |
|---|---|---|---|
| El alumno de ese pedido | Sí | Sí | Sí, mientras el pedido siga abierto |
| El dueño | Sí | Sí | Sí, mientras siga abierto |
| Otra persona con cuenta, un instructor (aunque sea el del curso) | **404** | **404** | **404** |
| Un anónimo | Va a entrar | Va a entrar | Va a entrar |

Se responde **404** (no 403) para que nadie averigüe qué números de pedido existen. El comprobante es un dato financiero: **un instructor no lo ve**.

## Cómo se guardan y se revisan los archivos
- El **comprobante** se guarda en `media/comprobantes/pedido-<n>-<código>.<extensión>`; el QR, en `media/sitio/qr-pago-<código>.<extensión>`. Los dos con un **nombre generado**: el que trae el navegador no se usa (puede traer rutas raras).
- `media/` **sigue sin ninguna ruta pública** (dos pruebas lo vigilan, y hay una más para el comprobante y otra para el QR): la única puerta son las vistas protegidas.
- Revisión (`cursos/comprobantes.py`, `paginas/apariencia.py`): el peso (5 MB para el comprobante, 2 MB para el QR); que la extensión sea de las permitidas; que el contenido **coincida** con la extensión (Pillow abre y verifica las imágenes; un PDF debe empezar con `%PDF-`); y un máximo de píxeles (12000 de lado el comprobante, 3000 el QR). La revisión de contenido del libro L6 (cap. 8) dice justo esto: el tipo que manda el navegador no es de fiar.
- Las **fotos** se abren en el navegador; el **PDF** se descarga. Siempre con `Cache-Control: private` y el tipo de contenido sacado de la extensión ya comprobada.
- Si el archivo ya no está en el disco, la página da 404, no un error 500.

## El panel: aprobar y rechazar (etapa 46)
**Pedidos** (solo el dueño: el grupo Instructor no tiene permisos, ni siquiera sobre sus propios cursos): lista con alumno, curso, monto, estado, fecha del comprobante y de la revisión; filtros por estado y curso; búsqueda por persona, correo o curso; en la ficha, el enlace al comprobante (por la vista protegida, nunca por `/media/`).

**Aprobar** (inscribe a la persona):
- **Desde la ficha:** en «decisión» se elige *Aprobar*.
- **Varios a la vez:** en la lista se marcan los pedidos y la acción **«Aprobar los pedidos seleccionados»**. Avisa cuántos se aprobaron y cuántos **ya estaban aprobados**.
- Aprobar **dos veces no duplica nada**: el pedido se bloquea mientras se decide, y la segunda vez ve lo que dejó la primera y no hace nada (ni cambia la fecha ni quién lo aprobó). Todo ocurre en una transacción: si la inscripción fallara, el pedido **no** queda aprobado.
- La inscripción queda con origen «Pago aprobado». Si el dueño ya la había inscrito a mano, esa se respeta (no se duplica ni se cambia).
- Se puede aprobar **sin comprobante** (un pago en efectivo o por WhatsApp): queda anotado quién lo aprobó y cuándo, y la ficha dice «Todavía no subió comprobante». También se puede aprobar un pedido ya rechazado (el dueño cambió de idea).

**Rechazar** (solo desde la ficha, porque pide un motivo):
- Se elige *Rechazar* y se **escribe el motivo** (hasta 300 letras): la persona lo lee en su pedido y puede subir otro comprobante. Sin motivo, el panel no deja.
- Solo se rechaza lo que está **en revisión**. Un pedido **aprobado no se rechaza** (para quitarle el acceso, se borra su inscripción en «Inscripciones»; el pedido sigue como aprobado y, si la persona vuelve a comprar, se crea uno nuevo). Un pedido sin comprobante no tiene nada que rechazar.
- Cuando la persona sube otro comprobante, la revisión anterior se borra (vuelve a «en revisión»).

**Lo que NO se puede hacer en el panel:** agregar, borrar ni editar a mano el monto, la moneda, la persona, el curso ni el estado. La ficha solo deja elegir la decisión y escribir el motivo; sin decisión, **no se guarda nada** (ni siquiera el motivo).

**Quién decide, comprobado en dos capas** (el permiso del panel y otra vez dentro de la función): solo el superusuario. Un miembro del equipo con permisos de «pedido» tampoco puede.

**Historial:** cada aprobación o rechazo queda en el historial del panel.

## Cómo está hecho
- `Pedido` (`cursos/models.py`, migración `cursos/0006`): alumno y curso con `PROTECT` (un pedido es un registro de dinero: no se borra por borrar un curso o una persona), monto y moneda **copiados al crear** (si el precio del curso cambia, el pedido conserva lo que se le dijo a la persona), estado, comprobante y sus fechas.
- Tres restricciones en la base: un pedido abierto por alumno y curso; monto mayor que cero; «en revisión» exige comprobante.
- `cursos/pagos.py`: `crear_pedido`, `subir_comprobante`, `aprobar` y `rechazar` son funciones sueltas (sin vistas ni panel). Las tres que cambian un pedido existente lo bloquean con `select_for_update` dentro de una transacción.
- `cursos/views_pagos.py`: `comprar`, `pagina_del_pedido`, `pedido_subir`, `pedido_comprobante`, `pedido_qr`.
- `AjustesSitio`: `moneda`, `qr_pago`, `datos_transferencia`, `instrucciones_pago` (migración `paginas/0009`).
- Los pedidos y el botón de comprar **no se indexan** (`robots.txt` y `noindex`).

## Lo que dicen los libros, y lo que no
- **L5 cap. 9 «Managing Payments and Orders»** (leído: la pasarela de pago, la sesión de pago, el webhook, las acciones del panel y la exportación): el libro cobra con **Stripe**; aquí no hay pasarela, así que el flujo (comprobante y aprobación humana) es propio. Lo que sí se toma: el **código de referencia** que vincula el pago con el pedido (`client_reference_id` en el libro; aquí, `PED-000123` en la glosa) y copiar el **precio pagado** en el pedido (`OrderItem.price` en L5 cap. 8).
- **L6 cap. 8 «Media Serving and File Uploads»** (leídas: seguridad de las subidas, `ImageField` y Pillow): generar el nombre en lugar de usar el del navegador, no confiar en el tipo que manda el navegador y comparar extensión y contenido.
- **Lo que los libros no dicen** (L5 y L6 no traen `transaction.atomic`, `select_for_update`, `on_commit` ni restricciones únicas con condición; solo `UniqueConstraint` sin condición en L5 cap. 1) se tomó de la **documentación oficial de Django 6.0** y se comprobó en la práctica con pruebas.
- El libro marca el pedido como pagado con `order.paid = True` **sin protegerse de repeticiones** (su webhook puede llegar dos veces): aquí aprobar dos veces no duplica nada (etapa 46). L5 cap. 9 también trae las **acciones del panel** (`export_to_csv` con `short_description`); la documentación oficial de Django 6.0 aporta el decorador `@admin.action(permissions=…)` y aclara que el permiso decide si la acción está **disponible**, no que se vuelva a comprobar al correrla: por eso se comprueba otra vez dentro de la función.

## Lo que esto NO hace
- **No verifica el pago con el banco.** Una persona compara el comprobante, y la plataforma no puede saber si es falso.
- **No hay reembolsos, facturas ni cupones.**
- **No convierte monedas:** el precio es un número y la moneda, un nombre.
- **No protege el video** de los cursos de pago (`docs/VIDEOS.md`): quien tenga el enlace de YouTube lo ve.
- **No envía correos** (etapa 47): hasta entonces el alumno ve el estado en el sitio.
- **No se probó con un QR ni con datos bancarios reales**, ni con ningún estándar de QR de un banco.
