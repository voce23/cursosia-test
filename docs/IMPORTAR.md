# Importar lecciones desde una lista (etapa 43)

En lugar de crear las lecciones una por una, el dueño o el instructor pega una lista y la plataforma crea de una vez las que faltan, sin duplicar.

## Cómo se usa
1. Panel → **Módulos** → abre el módulo → botón **Importar lecciones** (arriba a la derecha).
2. Pega una lección por línea: `título | enlace del video | minutos`. El enlace y los minutos son opcionales.
   ```
   Bienvenida | https://www.youtube.com/watch?v=jNQXAC9IVRw | 5
   Instalar Python | https://youtu.be/dQw4w9WgXcQ | 12
   Una lección que todavía no tiene video
   ```
   También sirve lo que copias de una hoja de cálculo (columnas separadas por tabulaciones). Las líneas en blanco se ignoran.
3. Pulsa **Revisar**: una tabla dice, línea por línea, si **se crea**, **se omite** (y por qué) o tiene un **error**. Todavía no se guarda nada.
4. Si te parece bien, **Importar N lecciones**. Se crean al **final del módulo**, en el orden de tu lista, y vuelves a la ficha del módulo con un mensaje («Se importaron 3 lecciones (3 omitidas por repetidas, 3 con error)»).

Lo que se importa es **exactamente el texto que revisaste** (va oculto en el segundo botón): si cambias el cuadro después de revisar, hay que volver a revisar.

## Qué es «repetido» (y por eso se omite)
| La línea… | Es repetida si… |
|---|---|
| trae un enlace de **YouTube** | ese video ya está en **cualquier lección del mismo curso** (de cualquier módulo), o antes en tu lista. Da igual la forma del enlace: `watch?v=`, `youtu.be/`, `embed/`, `shorts/` y `youtube-nocookie.com` cuentan como el mismo video. |
| trae **otro enlace** | esa dirección ya está en una lección del curso o antes en tu lista (la barra final no cuenta). |
| **no trae enlace** | ya hay una lección con ese título **en este módulo** (sin distinguir mayúsculas ni espacios), o antes en tu lista. |

Importar la **misma lista otra vez** no crea nada. El mismo video en **otro curso** no es repetido. Una línea con enlace nuevo y el título de una lección ya existente **sí se crea** (lo que manda es el video).

## Qué es un error (la línea se omite; las demás se importan)
Falta el título · título de más de 120 letras · enlace de más de 200 letras · enlace que no empieza con `http://` o `https://` (por ejemplo `javascript:` o `ftp://`) · enlace de YouTube sin un video reconocible (una **lista de reproducción**: hay que pegar el enlace de cada video) · minutos que no son un número entero entre 0 y 32767 · más de dos separadores en una línea (un título no puede llevar `|`).

Límites: **200 lecciones por vez** y 100.000 letras. Si pegas más, no se revisa nada y se pide hacerlo en partes.

## Quién puede
El **dueño**, y el **instructor** de ese curso, en los módulos de su curso. Para un instructor, el módulo de otro curso «no existe» (404). Hace falta poder cambiar el módulo **y** agregar lecciones. Lo importado queda en el historial del panel («Importada desde una lista…»).

## Cómo está hecho
- `cursos/importar.py`: funciones sueltas. `analizar()` lee y revisa la lista (**una sola consulta** a la base, aunque pegues 200 líneas) y no escribe nada; `importar()` crea las nuevas.
- `importar()` trabaja dentro de **una transacción** y con el **curso bloqueado** (`select_for_update`): si algo falla a la mitad no queda nada a medias, y dos importaciones seguidas (un doble clic) se turnan, así que la segunda ya ve lo que dejó la primera y no duplica.
- Una línea con error **no reserva** su video: si la línea 1 tiene un error y la 2 trae el mismo video, la 2 sí se crea.
- `cursos/admin.py` (`ModuloAdmin`): la dirección `…/<módulo>/importar/` va **antes** de las de Django (`<id>/` también atraparía `<id>/importar/`), el botón sale de `change_form.html` y la revisión de `importar.html`. Los títulos se muestran escapados.
- Sin migraciones.

## Lo que no se probó
- **Dos importaciones realmente simultáneas** (de dos pestañas a la vez): el bloqueo se comprobó leyendo que se pide y que todo es una transacción, no con dos conexiones en paralelo.
- Importar desde una **lista de reproducción de YouTube** o un archivo CSV subido: no existe; solo se pega texto (así no hace falta ninguna clave de YouTube).
- 200 lecciones reales en el navegador (se probaron 10 y, en las pruebas, 200 y 201).
- Lo copiado de Excel o de Google Sheets de verdad: se probó con tabulaciones escritas a mano.
