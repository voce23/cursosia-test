# Diseño y celular (etapa 41)

El sitio se ve y se maneja bien desde 320 px de ancho (un celular chico) hasta pantallas grandes. Todo el CSS está en `static/css/estilos.css`; no hay JavaScript.

## Qué hace
- **Menú plegable en tablets y celulares** (hasta 56 rem = 896 px): un botón «Menú» abre y cierra la lista. Se hace con una casilla oculta y su etiqueta (`#menu-abrir`), sin JavaScript. En pantallas grandes la casilla y el botón no existen y el menú se ve siempre.
- **Página actual marcada:** el menú marca con `aria-current="page"` (y un subrayado o una barra) el elemento donde estás. El inicio solo cuenta en «/»; el catálogo también cuenta dentro de un curso y de sus lecciones; un enlace a otro sitio nunca se marca (`es_actual` en `paginas/context_processors.py`).
- **Teclado:** el primer Tab llega a «Saltar al contenido» (aparece al recibir el foco y mueve el foco al `<main>`); todo lo que se puede tocar tiene un aro de foco visible (`:focus-visible`); Espacio abre y cierra el menú.
- **Tamaño de los toques:** botones, enlaces del menú, del pie, de las lecciones, de «anterior» y «siguiente», títulos del catálogo y campos de texto miden al menos 44 px de alto (la recomendación de WCAG para tocar con el dedo; el mínimo obligatorio de WCAG 2.2 AA es 24 px).
- **Textos largos:** una palabra o dirección larguísima se parte en vez de ensanchar la página (`overflow-wrap`). Los títulos usan `clamp()` para crecer y achicarse con el ancho.
- **Celular (hasta 30 rem = 480 px):** los botones ocupan todo el ancho, «Marcar como completada» queda debajo del texto y «anterior» / «siguiente» se apilan.
- **Zoom:** el navegador puede acercar la página (no se bloquea con `user-scalable=no`).

## Por qué una casilla y no `<details>`
El plan decía `<details>`. Con `<details>` el menú queda oculto cuando está cerrado, y mostrarlo siempre en pantallas grandes sin JavaScript solo funciona en navegadores muy nuevos (`::details-content`): en los demás el menú desaparecería del escritorio. La casilla oculta funciona en todos. A cambio, un lector de pantalla anuncia una «casilla» y no un «botón desplegable»: es la limitación de esta técnica.

## Cómo se revisó
- **Chrome real** con 14 páginas (anónimo y alumno: inicio, catálogo, curso gratis y de pago, lección, «Mi cuenta», página del sitio, preguntas, contacto, entrar, registro) en **5 anchos** (320, 360, 390, 768 y 1280 px): 70 combinaciones, midiendo desborde horizontal, controles de menos de 44 px, errores de consola y un solo `<h1>`.
- Con datos exigentes a propósito (títulos largos, un logo de 900 × 160 px, un nombre de sitio largo, un correo largo en el pie, una dirección de 130 letras seguidas):

| | Antes | Después |
|---|---|---|
| Páginas con desborde horizontal (320, 360 y 390 px) | 14 de 14 | 0 de 14 |
| Páginas con desborde horizontal (768 y 1280 px) | 4 de 14 | 0 de 14 |
| Páginas con controles de menos de 44 px | 14 de 14 | 0 de 14 |
| Altura de la cabecera en celular | 184 px | 98 px |
| Altura de la cabecera en escritorio | 61 px | 69 px |

  Con el aspecto normal del sitio (nombre corto, sin logo propio) la cabecera mide 61 px en celular. En escritorio subió 8 px por los botones de 44 px.
- **Teclado** en Chrome: primer Tab, Enter en el salto, Espacio en el menú.
- **Pruebas** (`tests/test_diseno.py`): estructura (un solo `<h1>`, viewport, idioma, enlace de salto, etiqueta del menú, orden casilla → etiqueta → menú, sin `<script>`), la página actual y las reglas clave del CSS. Lo que depende de los píxeles no se puede probar sin navegador: se repite la revisión de arriba al cambiar el CSS.

## Lo que no se probó
- Un teléfono físico (se usó Chrome con el tamaño de pantalla de un celular), Safari y Firefox.
- Un lector de pantalla (NVDA, VoiceOver, TalkBack).
- El panel del dueño (`/admin/`): es de Django y no se tocó.
- Un video de YouTube real dentro de la lección (en esta prueba el recuadro del video salió negro porque Chrome no tenía red).
- Modo oscuro: no existe.
- No hay animaciones, así que no hizo falta ninguna regla para «reducir movimiento».


# Rediseño «tipo Udemy» (etapa 59, primera parte)

El creador pidió un sitio de aspecto profesional, **tipo Udemy**, en **todas las páginas**. Se copian los *patrones* (cuadrícula de tarjetas con portada, filtros, cabecera y pie sobrios), no la marca ni datos que el sitio no tiene: **no hay calificaciones, estrellas ni «N estudiantes» inventados**.

## Qué cambió en esta etapa
- **Letra propia:** *Plus Jakarta Sans* (variable, 200–800, licencia OFL 1.1) en `static/fonts/` (28 KB, subconjunto `latin`: cubre ñ, tildes, ¿ ¡ « »). La sirve el propio sitio con `font-display: swap` y se precarga. **No** se usa Google Fonts: la política de privacidad dice «sin scripts de terceros» y la CSP es `font-src 'self'`. No trae `←`, `→` ni `✓`: esos signos salen con la letra del sistema.
- **Sistema de diseño en `:root`** (`static/css/estilos.css`): colores derivados de los tres que el dueño elige en el panel (`--marca-suave`, `--marca-oscura` con `color-mix`), radios, sombras con tinte del texto (no negro puro) y transiciones de 200 ms solo en `transform` y color. Quien prefiere menos movimiento no ve nada animado.
- **Ancho:** el contenido de **todas** las páginas mide `max(72rem, 80vw)`: al menos el 80 % de la pantalla (1536 px en una de 1920; 1152 px en una de 1366) y la cabecera y el pie usan la misma medida. `contenido--angosto` (40 rem) es una salida **temporal** de las páginas que aún no tienen su diseño ancho (etapas 60 y 61); cada una la pierde al rediseñarla, y una prueba vigila que el catálogo no la tenga.
- **Cabecera** fija con sombra sutil; «Entrar» (contorno) y «Crear cuenta» (relleno). **Pie** oscuro en dos columnas. Ícono de pestaña por defecto (antes el navegador pedía `/favicon.ico` y recibía 404).
- **Catálogo:** encabezado con el texto editable de la página de cursos, filtros «Todos / Gratis / De pago» como enlaces (`?precio=gratis|pago`, sin JavaScript; un valor raro se ignora) y cuadrícula de 5 → 4 → 2 → 1 columnas. Tarjeta: portada 16:9, título, resumen (2 líneas), instructor (solo si tiene nombre completo: nunca el nombre de usuario), «N lecciones · X h Y min» y precio abajo; toda la tarjeta es un clic (un solo enlace extendido con `::after`), con elevación al pasar el mouse.
- **Todo editable desde el panel:** la portada de cada curso (*Cursos → Portada*), el texto de la página de cursos (*Ajustes del sitio → Página de cursos*, vacío = el lema), el nombre del sitio y los colores. Lo que se cuenta (lecciones, minutos) sale de los módulos y lecciones del panel. La tarjeta sin portada se arma sola con las iniciales del título y un degradado de la marca (6 variantes).

## Cómo se revisó (31-dic-2026, Chrome real con Playwright, base temporal con 7 cursos)
- 1920, 1366, 768, 360 y 320 px: **sin desborde horizontal** en ninguno; 5, 4, 2, 1 y 1 columnas; la letra carga (`document.fonts.check`); el contenido mide 80 % (1920) y 88 % (1366).
- Consola del navegador: **0 violaciones de CSP**; el único error era el `favicon.ico` (arreglado).
- Pruebas: `tests/test_diseno.py` (letra declarada, precargada y propia; ninguna página pide recursos a otro sitio, con una prueba que comprueba que el detector sí detecta; ancho del 80 %; filtros), `tests/test_portada.py`, `tests/test_huella_estaticos.py` (el `.woff2` sale con huella y el CSS publicado apunta a ella).

## Lo que no se probó
- Contraste del texto sobre portadas **subidas por el dueño** (una foto clara): el título va debajo de la imagen, no encima, así que no depende de ella; solo las iniciales de la portada sin imagen van sobre un degradado.
- Safari y Firefox: `color-mix`, `:has()` y `line-clamp` son de 2023 en adelante; en un navegador más viejo se pierde el degradado de las portadas vacías y el recuadro de foco de la tarjeta, pero nada se rompe.


# Rediseño «tipo Udemy» (etapa 60): inicio, página del curso y lección

## Qué cambió
- **Inicio:** franja oscura con el nombre, el lema y el texto del sitio y el botón «Ver los cursos»; debajo, los **cursos más recientes** (con la misma tarjeta del catálogo) y los testimonios en cuadrícula. Trae 5 cursos y el quinto solo se ve donde caben 5 columnas (≥ 101 rem); en pantallas menores se ven 4 (4 → 2 → 1 columnas, siempre filas llenas).
- **Página del curso:** franja oscura arriba (ruta «Cursos / título», resumen, lecciones, duración e instructor) y dos columnas: a la izquierda «Lo que aprenderás», **el temario con módulos plegables** (el primero abierto; cada módulo dice sus lecciones y su duración), «Requisitos» y «Descripción»; a la derecha la **tarjeta de compra fija al bajar** (portada, precio, el botón que corresponda y «Este curso incluye»). En el celular la tarjeta queda arriba. La tarjeta va primero en el HTML.
- **Lección:** el video y el contenido a la izquierda y, a la derecha, el **índice del curso**: módulos en orden, cada lección numerada «N», la actual resaltada (`aria-current="page"`), las completadas con ✓ y el avance. Fijo al bajar desde 64 rem; en el celular queda debajo y se puede plegar.
- **`base.html`:** `<main>` ahora guarda un bloque `banda` (a todo el ancho) antes del contenedor `.contenido`. El contenedor de cada página mide `max(72rem, 80vw)`.

## Todo editable desde el panel (nada de texto fijo que el dueño no pueda cambiar)
- *Cursos*: **Lo que aprenderás** y **Requisitos** (un punto por línea; si están vacíos, esa parte no se muestra), Descripción, Portada, módulos y lecciones (con sus minutos y guías).
- *Ajustes del sitio → Página de inicio*: el texto del inicio, **mostrar los cursos recientes** (sí/no) y su **título** (vacío = sin título). El nombre y el lema salen de *Textos principales*.
- «Este curso incluye» NO es texto libre: se arma con lo que el curso tiene de verdad (lecciones, módulos, minutos, si hay guías PDF o EPUB). No promete nada que no exista; la frase «Se ve en la computadora y en el celular» es lo único fijo, y es cierta.

## Decisiones
- Lo que el dueño escribe sale **escapado** (un `<script>` en «Lo que aprenderás» se ve como texto; hay prueba).
- Las marcas de «Lo que aprenderás» y las flechas de los plegables se **dibujan con CSS** (bordes girados), no con caracteres: la letra del sitio no trae `✓` ni `›`.
- Los totales del curso (lecciones, minutos, guías) se calculan **en memoria** con lo que la página ya traía: **sin consultas nuevas** (6 en el curso; en la lección, las mismas con 4 o con 14 lecciones: hay prueba).
- Los títulos «Contenido del curso» salen **una sola vez** y la tarjeta va antes en el HTML: pruebas de etapas anteriores cortan la página por esos puntos.

## Cómo se revisó (31-dic-2026, Chrome real, base temporal con un curso de 13 lecciones en 3 módulos y un alumno con 4 completadas)
- 1920, 1366, 1024, 768, 360 y 320 px × inicio, curso y lección: **18 combinaciones sin desborde**; contenido a 83 % (1920) y 88 % (1366); tarjeta e índice `sticky` desde 1024 px y estáticos por debajo.
- Capturas del curso sin sesión (tarjeta «inicia sesión o crea tu cuenta»), con sesión y progreso (botón «Continuar con «Lección 5»»), y de la lección con su índice.
- `tests/test_pagina_curso.py` (28 pruebas) y las pruebas de etapas anteriores que tocan esas páginas (se actualizaron las que miraban el diseño viejo: «Precio: …», `<p class="lema">`, contar `min</span>`, 4 consultas del inicio → 5).

## Lo que no se probó
- **YouTube en la lección:** la lección de prueba no tenía video; el marco de YouTube no cambió de código, pero su tamaño dentro de la columna de 80 % no se vio en pantalla.
- **Sin revisión de lectores de pantalla** (el índice usa `aria-current`, un texto «(completada)» solo para lectores y `<details>` nativos; no se probó con NVDA ni VoiceOver).
- **Cursos con cientos de lecciones:** el índice de la lección lista todas; con muchas, el panel lateral tiene scroll propio (`max-height`), pero no se midió su peso.


# Rediseño «tipo Udemy» (etapa 61): cuenta, pedido, contacto, textos y errores — cierra el bloque 59–61

## Qué cambió
- **Entrar, crear cuenta y recuperar la contraseña (6 páginas):** un marco común (`cuentas/auth_base.html`): a la izquierda un panel de marca con el **nombre y el lema del sitio** (los del panel; solo en pantallas de 56 rem o más, decorativo: `aria-hidden`) y a la derecha la tarjeta con el formulario. En el celular, solo la tarjeta. Ningún texto ni el límite de intentos cambió.
- **Mi cuenta:** «Mis cursos» como tarjetas con su portada y su barra de avance; «Mis pedidos» como filas con su estado.
- **Pedido:** dos columnas desde 64 rem: a la izquierda el estado y el comprobante; a la derecha cómo pagar (instrucciones, QR y datos de transferencia). El **orden del HTML no cambia** (estado, cómo pagar, comprobante): solo el CSS lo acomoda.
- **Contacto:** el formulario en una tarjeta y, al lado, los datos que el dueño cargó (correo, WhatsApp, redes): **cada dato sale solo si está cargado**; sin ninguno, no se dibuja la columna.
- **Textos (legales y los que crea el dueño) y preguntas frecuentes:** columna de lectura de 46 rem (unos 70 caracteres por línea) centrada y, en los textos, **«Más información»** con las páginas que el dueño muestra en el pie, la actual marcada. Las preguntas son plegables con flecha dibujada en CSS.
- **Errores (404, 403, 403 del formulario):** bloque centrado con el código grande y los mismos botones. La **500** sigue **autónoma** (sin base, sin estáticos, sin etiquetas de plantilla; una prueba lo vigila): solo se le puso el mismo aire.
- **Pie siempre abajo:** en una página corta ya no queda a media pantalla (`body` en columna, `main { flex: 1 }`).
- **Se quitó** la salida temporal `contenido--angosto` y las reglas que nadie usaba; una prueba revisa todas las plantillas y el CSS.
- Pieza compartida nueva: `cursos/_portada.html` (imagen o iniciales), usada por el catálogo, el inicio, la tarjeta de compra y Mi cuenta; con `perezosa` la imagen se baja al acercarse (las de las listas sí, la de la tarjeta de compra —lo primero que se ve— no).
- Corregido de paso: la lista de ayuda de la contraseña iba dentro de un `<p>` (HTML inválido, se veía más pesada): ahora va en un `<div>`.

## Una decisión que conviene saber
El pedido pidió que **todo el contenido ocupe al menos el 80 %**. El contenedor de TODAS las páginas mide `max(72rem, 80vw)`, pero **el texto corrido no se estira a 1500 px**: una línea de 200 letras no se lee. Por eso los textos legales y las preguntas usan una columna de 46 rem centrada dentro de ese contenedor, y los formularios de cuenta una tarjeta de 30 rem dentro de su marco de ancho completo. Se puede ensanchar cambiando `46rem` en `.texto-layout` y `.texto-documento`.

## Cómo se revisó (1-ene-2027, Chrome real, base temporal; el sitio servido con `DEBUG=False` para ver la 404 de verdad)
- 13 páginas × 5 anchos (1920, 1366, 768, 360 y 320 px) = **65 combinaciones sin desborde horizontal**.
- Capturas de: entrar, crear cuenta, Mi cuenta (con un curso y un pedido), pedido (con QR y datos), contacto, preguntas, términos y 404.
- `tests/test_diseno_cuenta_y_textos.py` (41 pruebas), 16 mutaciones detectadas (3 de ellas tras escribir pruebas que faltaban).

## Lo que no se probó
- **La 500 y la 403 del formulario (CSRF) en pantalla:** la 500 no se puede provocar sin romper algo; su plantilla se probó por texto, no visualmente. La 403 sí usa el marco general y se ve igual que la 404.
- **Recuperar contraseña de punta a punta en el navegador** (el enlace del correo): lo cubren las pruebas automáticas de la etapa 47; aquí solo se vio la página de «enlace inválido».
- **Lectores de pantalla:** sin NVDA ni VoiceOver.
