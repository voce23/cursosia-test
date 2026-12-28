# La apariencia del sitio: logo y colores (etapa 38)

El dueño los cambia en **Páginas del sitio → Ajustes del sitio → Apariencia**. Sin tocar código.

| Qué | Cómo |
|---|---|
| **Logo** | PNG, JPG o WebP, hasta 2 MB y 2000 × 2000 píxeles. Sale en la cabecera y como icono de la pestaña. Se puede quitar (vuelve el de siempre). |
| **Nombre junto al logo** | Casilla: desmárcala si tu logo ya trae el nombre. Sin logo, el nombre siempre sale. |
| **Color de la marca** | Botones, enlaces y detalles. Selector de color del navegador (siempre entrega `#rrggbb`). |
| **Color de fondo** | El fondo de las páginas. Mejor uno claro: el texto del sitio es oscuro. |

## Reglas que se decidieron
- **El logo es lo ÚNICO de `media/` que se publica, y solo por una puerta**: la vista `/logo/` (`paginas/views.py: logo`). El resto de `media/` (las guías) sigue sin ninguna ruta (`docs/ARCHIVOS.md`); hay una prueba que lo vigila.
- **Nada de SVG.** Un SVG puede llevar scripts. Solo PNG, JPG o WebP, y la extensión tiene que coincidir con lo que la imagen es por dentro (Pillow la abre y la verifica). El tipo con que se entrega sale de la extensión, que ya se comparó con el contenido; además va `X-Content-Type-Options: nosniff`.
- **El nombre del logo lo pone el sitio** (`sitio/logo-<código>.<ext>`), nunca el del navegador. Como el código cambia con cada logo nuevo, la dirección lleva `?v=<código>` y el navegador no se queda con el viejo aunque el logo se guarde una semana en caché.
- **Un color mal escrito jamás llega al CSS.** Tiene que ser `#rrggbb`: se valida al guardar (modelo y formulario) y, por si alguien lo escribe en la base sin pasar por el panel, el context processor lo vuelve a comprobar y usa el de siempre (`color_o_defecto`).
- **Contraste.** El texto de los botones se elige solo (blanco u oscuro, el que se lea mejor sobre la marca). Si los colores elegidos se leerían mal (contraste menor que 4,5, la recomendación de las pautas de accesibilidad WCAG 2), el panel **avisa pero guarda**: la decisión es del dueño.
- **Hallazgo:** al escribir el avisador de contraste se vio que los colores de siempre del sitio (`#2f6bff` sobre `#f6f7fb`) daban 4,2, por debajo de 4,5. El azul de siempre pasó a `#2a62ee` (4,8 sobre el fondo; 5,2 con texto blanco): casi igual a la vista. El logo SVG de siempre conserva el azul viejo.

## Cómo está hecho
- `paginas/apariencia.py`: funciones sueltas (validar el logo, nombre, colores, contraste). `paginas/models.py`: `logo`, `nombre_junto_al_logo`, `color_marca`, `color_fondo` en `AjustesSitio` (migración `0006`). `paginas/widgets.py`: el logo actual en el panel, por `/logo/` y no por `/media/`.
- `paginas/context_processors.py` entrega los colores ya saneados; `templates/base.html` los pone en un `<style>` con variables CSS (`--color-marca`, `--color-fondo`, `--color-sobre-marca`) después de la hoja de estilos.
- **Dependencia nueva:** Pillow (`pillow==13.0.0` en `requirements.txt`), para abrir y verificar la imagen.

## Lo que no se probó
- Logos con transparencia o animados (un WebP animado se acepta; un PNG con transparencia se ve sobre el fondo blanco de la cabecera).
- Imágenes enormes en píxeles pero livianas en bytes (una «bomba de descompresión»): se limita a 2000 × 2000 y Pillow tiene su propio tope, pero no se probó una real.
- Que el servidor instale Pillow (`pip` desde `requirements.txt`): se comprueba al subir al servidor.
- El navegador de colores en Safari antiguos (si no muestra el selector, se escribe `#rrggbb` a mano).
- Los metadatos (EXIF) del logo no se borran.
