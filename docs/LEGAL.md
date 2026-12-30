# Los textos legales (etapa 48)

> **Esto NO es consejo legal.** Los cinco textos son un **punto de partida** que escribió una IA a partir de lo que el sitio hace. **No los revisó ningún abogado.** Antes de publicarlos, hazlos revisar por un abogado de tu país (el dueño es de Bolivia; yo no pude confirmar qué ley aplica en cada punto, ver más abajo).

## Qué hay
La migración `paginas/0011` crea **cinco páginas en borrador** (sin publicar, para el pie de página). Se editan en el panel, en **Páginas del sitio → Páginas**, como cualquier otra:

| Página | Dirección | Qué cubre |
|---|---|---|
| Términos y condiciones | `/p/terminos/` | Qué ofrece el sitio, la cuenta, cómo se paga y cuándo se activa el acceso, propiedad del contenido, uso correcto, lo que no se promete, cambios y ley aplicable |
| Política de privacidad | `/p/privacidad/` | Qué datos se guardan, para qué, quién los ve, con quién se comparten, cuánto tiempo, derechos de la persona, seguridad y menores |
| Política de cookies | `/p/cookies/` | Las dos cookies del sitio y el video de YouTube |
| Política de reembolsos | `/p/reembolsos/` | Cuándo y cómo se devuelve el dinero (casi todo son huecos: lo decide el dueño) |
| Aviso legal | `/p/aviso-legal/` | Quién es el titular del sitio y cómo contactarlo |

Si el dueño ya tenía una página con esa dirección corta, la migración **no la toca**. **Tampoco actualiza un borrador ya sembrado:** si cambia `paginas/legales.py` (por ejemplo, el párrafo de los intentos de la etapa 50), las páginas que ya están en una base no se modifican: copia el párrafo nuevo a mano desde el panel.

## Cómo se completan y se publican
1. Cada texto trae partes con la marca **`[COMPLETAR: …]`** (nombre o razón social, NIT, dirección, correo, plazos de devolución, ciudad de los tribunales, proveedor de correo…) y, arriba, un aviso de revisar con un abogado.
2. En la lista de páginas, la columna **«por completar»** dice cuántas partes faltan en cada una.
3. **El panel no deja publicar una página con alguna marca** («Todavía quedan 9 partes por completar…»): el público nunca verá un «[COMPLETAR: nombre del titular]». Se llenan las partes, se borra el aviso de arriba y recién entonces se marca «Publicada».
4. Las páginas publicadas con «mostrar en el pie de página» salen enlazadas abajo en todo el sitio.

## Aceptar los términos al crear la cuenta
- La página de registro tiene una casilla obligatoria: **«Acepto los términos y condiciones y la política de privacidad»**, con los enlaces (solo a las páginas ya publicadas: términos, privacidad y cookies; se abren en otra pestaña para no perder lo escrito).
- Se guarda **cuándo** la marcó (`Usuario.acepto_terminos_el`, migración `cuentas/0002`); el dueño lo ve en la ficha del usuario (solo lectura).
- En un curso de pago, junto al botón «Comprar» se enlaza la política de reembolsos (si está publicada). No hay casilla extra al comprar.

**Lo que esto NO resuelve:**
- Las **cuentas anteriores** a esta etapa y las que crea el dueño no tienen fecha de aceptación (quedan vacías); no se les pide aceptar de nuevo.
- **No se guarda qué versión** del texto aceptó cada persona, y si cambias los términos no se les pide volver a aceptar.
- Si el sitio se publica **sin** páginas publicadas, la casilla existe pero no enlaza nada: publica antes los textos.

## Lo que los textos dicen del sitio, y cómo se comprobó
Todo esto se verificó el 29-dic-2026 y **hay pruebas que lo vigilan** (si el sitio cambia y el texto queda desactualizado, una prueba falla):
- **Cookies:** el sitio pone solo `sessionid` (la sesión: se borra al salir y vence a las **2 semanas**, `SESSION_COOKIE_AGE`) y `csrftoken` (seguridad de los formularios: **52 semanas**, `CSRF_COOKIE_AGE`). Se comprobó en Chrome: tras registrarse y navegar, esas dos y ninguna más.
- **Sin analítica ni scripts de terceros:** ninguna página carga un `<script src=…>`. El único recurso externo es el video de YouTube (`youtube-nocookie.com`).
- **Datos que se guardan:** cuenta (nombre de usuario, correo, contraseña cifrada, fecha de aceptación), avance de lecciones, pedidos y comprobantes, mensajes de contacto, correos enviados (sin los de recuperar contraseña), los intentos que frenan el abuso (etapa 50: qué se intentó, IP, hora y una huella del usuario o correo, no su texto; se borran solos a las 24 horas) y el registro técnico del servidor (IP, fecha y dirección pedida; errores).
- **Quién ve qué:** los comprobantes solo los ven quien los subió y el dueño; los instructores no ven pagos (etapas 45 y 46).
- **Cómo se paga:** QR o transferencia con comprobante revisado a mano; el acceso se activa al aprobar; el monto es el del pedido.

## De dónde salió (regla de oro 1)
- **L6 cap. 9** (el único pasaje de los libros): en la Unión Europea y otras jurisdicciones hay que avisar al usuario si el sitio pone cookies, y «it is your responsibility to ensure that the code meets these obligations»; recomienda apps como *Django Cookie Consent* o *Django Cookie Law* y evitar proyectos abandonados. **L5 no trae nada** (se buscó con `grep`: cookies, privacidad, términos, GDPR). **No se instaló ninguna app de consentimiento de cookies**: este sitio solo pone cookies **técnicas necesarias** (sesión y seguridad), y no se probó qué exige la ley boliviana al respecto.
- **Normas de Bolivia (solo resultados de una búsqueda web, no leí los textos completos):**
  - La **Constitución** (art. 130) establece la *acción de protección de privacidad* (el habeas data): conocer, objetar y obtener la eliminación o rectificación de los datos registrados. [Texto](https://bolivia.justia.com/nacionales/nueva-constitucion-politica-del-estado/primera-parte/titulo-iv/capitulo-segundo/seccion-iii/).
  - **No encontré una ley general de protección de datos personales vigente**; sí un [anteproyecto de AGETIC de 2024](https://agetic.gob.bo/wp-content/uploads/2024/08/DATOS-PERSONALES-PRESENTACION-ANTEPROYECTO-DE-LEY-2024-firmado.pdf) cuyo estado **no pude confirmar**. Un resumen: [DLA Piper](https://www.dlapiperdataprotection.com/?c=BO&t=law). El DS 1793 reglamenta la Ley 164 (telecomunicaciones y TIC).
  - La **Ley 453** (derechos de las usuarias, usuarios, consumidoras y consumidores) alcanza a las relaciones entre proveedores de productos o servicios y quien los consume ([texto](https://www.wipo.int/wipolex/es/legislation/details/14916), [reglamento DS 2130](https://www.bcb.gob.bo/webdocs/normativa/2014%20-%20DS%202130%20-%20Reglamenta%20Ley%20N°%20453%20Consumidores.pdf)). **No encontré qué dice sobre la devolución de cursos en línea.**
  - **Facturación:** hay un [boletín del SIN](https://www.impuestos.gob.bo/wp-content/uploads/2025/10/BOLETIN-14-20-vrs-5.pdf) sobre facturación en línea, pero **no resuelve si vender cursos digitales obliga a emitir factura**.
- **Lo que no dicen los libros ni encontré:** qué debe llevar cada política según la ley boliviana. Los textos usan lo habitual en sitios de cursos y **lo dejan marcado para que un abogado lo confirme**.

## Pendiente de decidir o consultar (no lo resuelve el software)
1. **Facturación:** el sitio **no emite facturas ni comprobantes tributarios**. Consulta con un contador si debes hacerlo (y si el comprobante que sube el alumno basta).
2. **Reembolsos:** qué ofreces, en qué plazo y qué pasa con las guías ya descargadas.
3. **Datos del titular:** nombre o razón social, NIT, dirección y correo, que van en términos, privacidad y aviso legal.
4. **Menores de edad:** el texto lo deja como hueco.
5. **Cuánto tiempo guardar los registros de pagos** (obligaciones contables).
6. **Borrar una cuenta:** los pedidos protegen a la persona y al curso (`PROTECT`): no se puede borrar un usuario con pedidos. La política de privacidad lo dice, pero conviene que el abogado revise si eso cumple con el derecho de eliminación.
7. **YouTube:** el texto afirma que YouTube puede guardar sus propios datos al reproducir; **no se comprobó** qué guarda con tu curso. Hay un hueco marcado.
8. **Correo con tu dominio:** si el correo sale desde tu propio dominio, SPF/DKIM/DMARC (etapa 47) también son parte de cumplir con la privacidad de quien te escribe.

## Cómo está hecho
- `paginas/legales.py`: los cinco textos (`PAGINAS`) y `por_completar()` (cuenta las marcas; no importa si van en mayúsculas o con espacios).
- `Pagina.clean()` (`paginas/models.py`): bloquea publicar con marcas; la lista del panel muestra la columna «por completar».
- `paginas/migrations/0011_paginas_legales.py`: siembra con `get_or_create` (no pisa nada, se puede correr dos veces).
- `cuentas/forms.py`: la casilla `acepto` (obligatoria) y la fecha al guardar; el campo `acepto_terminos_el` no se puede escribir desde el formulario.

## Lo que esto NO hace
- **No es asesoría legal ni garantiza cumplir la ley de ningún país.**
- **No pide aceptar de nuevo** cuando cambian los textos ni guarda la versión aceptada.
- **No tiene banner de cookies** (solo hay cookies técnicas necesarias; confirma con tu abogado que no hace falta).
- **No exporta ni borra los datos de una persona** con un botón: se hace a pedido, desde el panel.
