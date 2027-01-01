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
