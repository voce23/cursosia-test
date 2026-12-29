# SEO y velocidad (etapa 42)

## Qué dicen los libros y la documentación (revisado en la etapa 44)
- **Mapa del sitio:** L5 (cap. 3, «Adding a sitemap to the site») dice que el framework de sitemaps «depende de `django.contrib.sites`», con el dominio guardado en la base y editable en el panel (por eso sus ejemplos salen con `example.com`); la documentación de Django 6 también pide instalarlo. **En la práctica funciona sin él:** la vista usa `get_current_site`, que sin `sites` devuelve `RequestSite(request)` (se leyó en el código de Django y se comprobó con pruebas y con `curl`). Aquí se evitó la app y su migración; el dominio sale del pedido o de `SITIO_URL`. El libro también usa `changefreq`; Google la ignora y aquí no se incluye.
- **Miniaturas:** L6 (cap. 8) usa `Image.thumbnail`, que achica en sitio, mantiene la proporción y nunca agranda. La primera versión del logo achicado calculaba la escala a mano con `resize`; se simplificó para usar `thumbnail`.
- **Los libros no dicen nada** de `robots.txt`, `noindex`, Open Graph ni datos estructurados: se apoyó en la documentación oficial de Google (leída): «para que la regla `noindex` funcione, la página no debe estar bloqueada por `robots.txt`» (por eso `/entrar/` y `/registro/` llevan `noindex` y no están en `robots.txt`) y los datos de `Course` (`name` y `description` obligatorios; `provider` recomendado en la tabla y exigido en las guías técnicas: se incluye).

## Qué ven los buscadores y las redes sociales
- **Título y descripción de cada página.** El `<title>` ya existía. La descripción (`<meta name="description">` y `og:description`) sale de:
  - el **curso**: su resumen;
  - una **página del sitio**: las primeras ~160 letras de su texto (cortadas en una palabra entera);
  - el **inicio y todo lo demás**: la «descripción del sitio», que el dueño escribe en *Ajustes del sitio → Buscadores y redes sociales* (máximo 160 letras). Si está vacía se usa el lema.
- **Dirección canónica** (`<link rel="canonical">`) y `og:url`: la dirección completa **sin parámetros** (`/cursos/?utm_source=x` cuenta como `/cursos/`).
- **Al compartir en redes:** `og:title`, `og:description`, `og:url`, `og:site_name`, `og:locale` (`es_LA`), `og:type` y `twitter:card`. Si el sitio tiene logo, también `og:image` (el logo, con dirección completa).
- **Datos estructurados** (`schema.org/Course`, en JSON) solo en la página de un curso: nombre, descripción, dirección, quién lo ofrece y, si es gratis, `isAccessibleForFree`. No se dice el precio porque la moneda no está definida en el sitio. El texto va escapado: un título con `</script>` no puede cerrar la etiqueta.

## La dirección pública: `SITIO_URL` (opcional)
Las direcciones completas (canonical, `og:url`, `og:image`, el mapa del sitio y `robots.txt`) salen de la variable `SITIO_URL` del `.env`, por ejemplo `SITIO_URL=https://lms.yase.my` (sin barra final; si la pones, se quita). Si queda vacía, se usa la que llega en el pedido: el esquema (`http` o `https`) y el dominio.

> **Corrección (etapa 44):** al principio anoté que en el servidor habría que agregar `SITIO_URL` o las direcciones saldrían con `http`. **No es así:** el servidor ya fija `SECURE_PROXY_SSL_HEADER` y nginx le pasa `X-Forwarded-Proto` (que Cloudflare manda como `https`), así que en tráfico real las direcciones ya salen con `https://lms.yase.my` sin `SITIO_URL`. Mi prueba interna en el servidor salió con `http` porque no mandaba ese encabezado (se comprobó en el ensayo, con y sin él). `SITIO_URL` sirve de seguro si algún día el proxy no manda el encabezado.

## Lo que NO debe guardar un buscador
| Página | Cómo se evita |
|---|---|
| Lecciones, «Mi cuenta», entrar, registro | `<meta name="robots" content="noindex, nofollow">` **y** la cabecera `X-Robots-Tag: noindex, nofollow` |
| Una página del sitio en borrador (la ve el dueño) | `noindex` |
| `/admin/`, `/cuenta/`, `/salir/`, las lecciones y los botones de inscribirse | prohibidos en `robots.txt` |

`/entrar/` y `/registro/` llevan `noindex` pero **no** están en `robots.txt`: si se prohibieran, el buscador no podría leer el `noindex`. Las lecciones sí están en `robots.txt` porque un anónimo nunca ve su contenido (lo manda a entrar).

## `robots.txt` y `sitemap.xml`
- `/robots.txt`: texto plano con lo anterior y la línea `Sitemap:`. Caché de una hora.
- `/sitemap.xml`: el inicio, el catálogo, el contacto, las preguntas (solo si hay alguna visible), los **cursos publicados** (con la fecha de su último cambio) y las **páginas publicadas**. Nunca borradores, lecciones, cuenta ni entrar. Tres consultas a la base sin importar cuántos cursos haya. Caché de una hora.

## Velocidad
Medido en Chrome (esta laptop, sin red real) con un logo de 1,7 MB, lo más pesado que el panel acepta:

| | Antes | Después |
|---|---|---|
| Lo que baja el navegador en el inicio | **3.530 KB** | **52 KB** |
| El logo | 1.759 KB, bajado dos veces (como imagen y como icono de pestaña) | 20 KB, dos veces |

El HTML ya era liviano (3 KB; 1 KB con gzip) y el CSS también (5,7 KB, con la huella en el nombre). Lo único caro era el logo: el panel acepta hasta 2 MB y 2000 × 2000 píxeles, y se mostraba a 36 px de alto. Ahora `/logo/` lo sirve **achicado a 72 px de alto (el doble de lo que se ve, para pantallas de alta densidad) y 360 px de ancho como máximo**, con el mismo formato y la transparencia, y lo guarda en memoria (un logo nuevo tiene otro nombre, así que nunca queda uno viejo). Un logo que ya es chico se sirve tal cual. Un WebP animado queda con su primer cuadro.

Las pruebas vigilan un presupuesto: un solo CSS, ningún JavaScript ni recurso de otros sitios en las páginas públicas, y el HTML del inicio y del curso por debajo de un peso.

### Lo que se encontró y no se cambió
- **El video de YouTube pesa ~4,8 MB por lección** (medido: los scripts y estilos del reproductor de YouTube, que carga entero aunque nadie pulse «play»). `loading="lazy"` no ayuda porque el video está arriba. La solución habitual es una *portada*: se muestra la miniatura con un botón y el reproductor solo se carga al pulsar. Cambia lo que ve el alumno (un clic más), así que queda como decisión del dueño.
- **nginx del servidor** (en el repositorio `servidor-casa`; requiere `sudo`; la corrección ya está preparada y probada en el ensayo de la etapa 44, `docs/ENSAYO.md`, y falta aplicarla): no comprime el CSS (`gzip_types` sin `text/css`: 5,7 KB sin comprimir en vez de ~1,5 KB) y guarda los archivos con huella solo 7 días (podrían ser un año, porque su nombre cambia cuando cambia el contenido). Se ajusta en la etapa 44 (ensayo con nginx).
- **Sin `width` y `height` en el logo propio:** el alto ya lo fija el CSS (36 px) y guardar las medidas pediría dos columnas más y leer el archivo en cada página. Si el logo no está en caché, el nombre del sitio puede moverse un instante al cargar.

## Lo que no se probó
- Que Google o Facebook lo muestren: `lms.yase.my` está tras Cloudflare Access y ningún buscador ni red social lo ve. Se probó con `curl` y Chrome, y con las pruebas, no con las herramientas de Google (Search Console, prueba de resultados enriquecidos) ni el depurador de Facebook.
- Cifras de laboratorio (esta laptop, `localhost`): sirven para comparar antes y después, no son la velocidad real de un alumno con un celular y datos móviles.
- Un logo de 2 MB subido de verdad por el panel hasta el servidor (se probó con una imagen grande creada en la base de prueba).
- `SITIO_URL` en el servidor real: **no hace falta** (ver la corrección arriba); lo que sí se comprobó, con un nginx local y la cabecera `X-Forwarded-Proto: https`, es que las direcciones salen con `https`.
