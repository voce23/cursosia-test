# La inscripción, el curso de pago bloqueado y el progreso (etapas 39 y 40)

Quien no está inscrito no ve las lecciones ni baja las guías. La página del curso (qué enseña, qué lecciones tiene) sigue siendo pública.

## Quién entra a las lecciones y a las guías

| Quién mira | ¿Entra? | Qué pasa si no |
|---|---|---|
| Un anónimo | No | Va a «Entrar» y, al entrar, vuelve a donde estaba. |
| Alguien con cuenta, sin inscripción en ESE curso | No | Vuelve a la página del curso con el aviso «primero inscríbete en el curso». |
| Un inscrito | Sí | |
| El instructor de ese curso | Sí, sin inscribirse (vista previa) | |
| El dueño (superusuario) | Sí, sin inscribirse | |
| Un instructor de OTRO curso, o cualquier miembro del equipo | No | Igual que cualquier persona con cuenta. |

Un borrador sigue dando 404 para todos, también para el dueño en el sitio público.

El control está en `cursos/acceso.py` (`tiene_acceso` y `exigir_acceso`) y lo usan las dos puertas: la página de la lección y la descarga de la guía. Se revisa **antes** de buscar la lección: quien no tiene acceso recibe la misma respuesta para una lección real y para una inventada, y no averigua cuáles tienen guía.

## Cursos gratis y cursos de pago

- **Gratis (precio 0):** en la página del curso, quien tiene cuenta ve «Inscribirme gratis». Es un formulario que manda un POST: un enlace normal (GET) no inscribe. La inscripción queda con origen `gratis`. Pulsarlo dos veces no duplica nada (`get_or_create` y la restricción única de la base).
- **De pago:** nadie se inscribe solo. La página muestra el **aviso de los cursos de pago**, que el dueño edita en *Ajustes del sitio → Cursos de pago* (texto plano, sin HTML), con un botón hacia la página de contacto. Ahora se compra con QR o transferencia y comprobante (`docs/PAGOS.md`); mientras se termina la aprobación (etapa 46), **el dueño sigue pudiendo inscribir a mano**.
- Si el dueño cambia el precio de un curso, las inscripciones que ya existen conservan su acceso.

## Cómo inscribir a mano (dar acceso a un curso de pago)

1. Panel → **Inscripciones** → *Agregar inscripción*.
2. Escribir el nombre de la persona y del curso (los dos campos buscan mientras escribes). El origen queda en «Manual».
3. Guardar. La persona ya puede entrar. Para quitarle el acceso, borra su inscripción.

La lista de inscripciones se puede filtrar por origen y por curso, y buscar por usuario, correo o curso. En la lista de **Cursos** hay una columna «inscritos».

Solo el dueño ve las inscripciones: el grupo «Instructor» no tiene permisos sobre ellas.

## El progreso (etapa 40)

Cada inscrito marca las lecciones que completó, y el curso le muestra cuánto lleva.

- **En la lección:** el botón «Marcar como completada» (o «Marcar como pendiente» si ya la marcó) y «Llevas 3 de 6 lecciones».
- **En el curso:** una barra con «3 de 6 lecciones · 50 %», una ✓ junto a cada lección hecha y un botón que lleva a la **primera lección pendiente**: «Empezar el curso», «Continuar con «…»» o, si ya terminó todo, «¡Curso terminado! Repasar desde el principio». Si el dueño agrega una lección, el curso deja de estar terminado.
- **En «Mi cuenta»** (`/cuenta/`): «Mis cursos», con el avance de cada uno (solo los publicados).
- **El dueño y el instructor** ven las lecciones sin inscribirse, y su progreso **no se guarda**: la página se lo dice. Si el dueño quiere probar el progreso, se inscribe él mismo (desde «Inscripciones» en el panel).
- **En el panel:** la lista de inscripciones tiene la columna «progreso» («3 de 6»). Al abrir una inscripción se ven las lecciones que completó, con una casilla «Eliminar» para quitarlas (reiniciar su avance). Agregar marcas a mano no se puede: marcar es cosa de la persona.

## Cómo está hecho
- `Inscripcion` (`cursos/models.py`, migración `0004`): alumno, curso, origen (`gratis`, `manual`, `pago`) y fecha. Una persona no puede tener dos inscripciones en el mismo curso (restricción única).
- El curso está **protegido** (`PROTECT`): un curso con inscritos no se borra; el panel avisa. Hay que quitar primero sus inscripciones. Si se borra a la persona, sus inscripciones se borran con ella.
- `AjustesSitio.aviso_curso_de_pago` (migración `paginas/0007`).
- La lista de inscripciones del panel usa `list_select_related`: las mismas consultas con 1 fila que con 100.
- `LeccionCompletada` (migración `0005`): cuelga de la **inscripción** (no del usuario), única por inscripción y lección. Si se borra la inscripción o la lección, sus marcas se borran con ellas.
- Marcar y desmarcar son idempotentes: el formulario manda `marcar=si` o `marcar=no`, no un interruptor. Así un doble clic o dos pestañas no deshacen lo hecho. Un valor distinto da 400.
- `cursos/progreso.py` hace las cuentas (total, hechas, porcentaje, cuál sigue) sobre los módulos y lecciones que el curso ya trae cargados: la página del curso gasta las mismas consultas sin ninguna lección completada que con todas (así lo vigila una prueba). Solo cuentan las lecciones que el curso tiene hoy.
- «Mis cursos» y la columna del panel cuentan con `Count(..., distinct=True)`: dos uniones (lecciones y marcas) sin `distinct` se multiplican entre sí («12 de 4»).

## Lo que esta etapa NO protege
- **El video.** El enlace de YouTube (público o no listado) lo ve cualquiera que lo tenga; la plataforma protege la página, el PDF y el EPUB. Para los cursos de pago, la solución real es un servicio de video con enlaces protegidos (`docs/VIDEOS.md`).
- **Una guía que ya se descargó.** Quien la bajó la tiene; quitarle la inscripción no se la borra.
- **El pago.** Todavía no hay cobro en la plataforma: el dueño cobra por fuera y aprueba inscribiendo a mano (etapas 45 y 46).

## Lo que no se probó
- La página de una lección con un video de YouTube de verdad dentro (se probó sin video).
- Cientos de lecciones en un curso (las pruebas usan cuatro; las consultas no crecen con el número, pero no se midió el tiempo).
- Dos pedidos de inscripción exactamente simultáneos (los cubre la restricción única de la base; se probó con dos pedidos seguidos, no a la vez).
