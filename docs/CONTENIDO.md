# El contenido de la web, desde el panel (etapa 37)

Todo lo que ve el público se edita en el panel del dueño, sin tocar código. Lo que se agregó en esta etapa vive en **Páginas del sitio**:

| Qué | Dónde se ve | Notas |
|---|---|---|
| **Ajustes del sitio** | todas las páginas | nombre, lema, texto de inicio, y (nuevo) correo, WhatsApp y redes: salen en el pie |
| **Elementos del menú** | el menú de arriba | etiqueta, a dónde lleva, orden y visible; el orden y «visible» se cambian directo en la lista |
| **Páginas** | `/p/<dirección corta>/` | quiénes somos, términos, privacidad… Marcadas «en el pie» salen abajo |
| **Preguntas frecuentes** | `/preguntas/` | se agrega al menú con el destino «Preguntas frecuentes» |
| **Testimonios** | página de inicio | solo texto (sin fotos) |

Entrar, Crear cuenta, Salir y el nombre de usuario NO están en el menú editable: salen solos según quién mira.

## Reglas que se decidieron
- **El texto es texto, no HTML.** Se escribe en párrafos (una línea en blanco los separa) y se muestra escapado: nadie puede meter scripts por una página, una pregunta o un testimonio. Más adelante se podría permitir formato, con una lista corta de etiquetas permitidas.
- **Un borrador no se ve.** Una página sin publicar da 404 al público (también a un alumno con sesión); solo el dueño la ve, con el aviso «Borrador». Un elemento del menú que lleva a una página en borrador no se muestra.
- **Un enlace externo** (otro sitio) se abre en otra pestaña con `rel="noopener noreferrer"`, y solo acepta direcciones `http(s)://` (nada de `javascript:`).
- **WhatsApp**: solo números con el código del país, sin el `+`. El pie arma el enlace `https://wa.me/<número>`.
- **Solo el dueño** edita todo esto: un instructor no tiene permisos sobre estos modelos.
- **Los textos legales los escribe (o los revisa) el dueño.** La plataforma da el lugar (una página «en el pie»), pero no trae texto legal: lo que sirva para tu país y tu negocio lo decide una persona que sepa. Llegará un recordatorio en la etapa de textos legales.

## Cómo está hecho
- `paginas/models.py`: `Pagina`, `ItemMenu`, `PreguntaFrecuente`, `Testimonio` y los campos nuevos de `AjustesSitio` (migración `0004`).
- `paginas/context_processors.py`: entrega a TODAS las páginas el nombre del sitio, el menú y el pie (3 consultas pequeñas). Las vistas ya no arman esos datos.
- `paginas/migrations/0005`: siembra el menú que ya tenía el sitio (Inicio, Cursos, Acerca de, Contacto) y la página «Acerca de» (antes era una plantilla en el código; ahora es `/p/acerca/`). Solo si el menú está vacío: si el dueño ya armó el suyo, no se toca.
- **Cambió una dirección:** `/acerca/` pasó a `/p/acerca/` (el sitio no está público todavía, no hay enlaces viejos que romper).

## Lo que no se probó
- Un menú con muchos elementos en pantallas pequeñas (el CSS del menú es el de antes; la etapa de diseño lo revisa).
- Contenido en otro idioma o con emojis largos.
- Cada página del sitio hace 3 consultas más (ajustes, menú, pie). Es poco, pero crece si se agregan más datos globales; si molestara, se puede guardar en caché.
