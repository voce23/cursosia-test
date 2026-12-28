# Dónde guardar los videos (decidido el 28-dic-2026, video 32)

**Decisión:** los cursos **gratis** usan YouTube público. Los cursos **de pago** usan un servicio de video con enlaces protegidos; cuál, se decide con los números del creador (`python manage.py costo_videos`). Los precios y las políticas cambian: antes de contratar, se comprueban en la página del servicio.

## Por qué YouTube no es para los cursos de pago
Las políticas de YouTube para desarrolladores («F. User Experience > 3. Playback Integrity»), texto literal:

> API Clients must not charge users to watch content in an embedded YouTube player.

Y también: no se puede exigir una acción distinta de pulsar «play» (el inicio de sesión y la verificación de edad propios del sitio sí están permitidos). El texto **no dice** si un muro de pago alrededor de la página cuenta como «cobrar por ver el reproductor»; es una interpretación y no es asesoría legal, así que no se arriesga el curso de pago. Además, un video «no listado» lo ve cualquiera que tenga el enlace.

## Las opciones (precios publicados, consultados el 28-dic-2026)
| Opción | Qué se paga | Protección del enlace |
|---|---|---|
| YouTube | Nada en las páginas leídas | Un «no listado» lo ve quien tenga el enlace; no es para cobrar |
| Cloudflare Stream | $5 al mes por cada 1.000 minutos guardados + $1 por cada 1.000 minutos vistos | URLs firmadas y dominios permitidos (documentación de Cloudflare) |
| Bunny Stream | $0,01 por GB guardado + $0,010 a $0,060 por GB entregado según la región (Sudamérica $0,045); mínimo $1 al mes | No aparece en la página de precios; se debe leer su documentación |
| Vimeo | Planes desde $9 al mes (facturado al año); la privacidad por dominio empieza en Core ($24,50 al mes) | Privacidad por dominio |
| Servidor propio (casa) | La electricidad y tu internet; tu **subida** limita cuántos ven a la vez | Lo que tú programes |

Lo que **no se probó**: ningún servicio de video se contrató ni se probó con la plataforma; las cifras son las de sus páginas.
