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
