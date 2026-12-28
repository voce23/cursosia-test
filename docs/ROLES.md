# Los roles del panel (etapa 35)

Dos roles, y nada más por ahora:

| Rol | Cómo se es | Qué ve y qué hace |
|---|---|---|
| **Dueño** | Superusuario (`createsuperuser`) | Todo: cursos de todos, usuarios, ajustes, mensajes. Publica, pone precio y asigna instructor. |
| **Instructor** | Miembro del equipo (`is_staff`) + grupo **Instructor** | Solo SUS cursos, y los módulos y lecciones de ellos. Crea y edita contenido. |

## Qué NO hace un instructor
- No ve ni toca los cursos, módulos o lecciones de otro instructor (ni escribiendo la dirección a mano).
- No **publica** un curso, no cambia su **precio** y no cambia de **instructor**: lo decide el dueño. Un curso nuevo nace borrador, gratis y a su nombre.
- No borra cursos (sí módulos y lecciones). No entra a usuarios, ajustes del sitio, mensajes ni grupos.

## Cómo está hecho
- `Curso.instructor` (migración `0003`): quién arma el curso. Si el instructor se borra, el curso queda sin instructor (`SET_NULL`), no se borra.
- `cursos/roles.py`: el grupo «Instructor» y sus permisos, que se crean después de cada `migrate` (`post_migrate`). **Se crea una sola vez**: si el dueño le cambia los permisos en el panel, otro `migrate` no se los devuelve.
- `cursos/admin.py` (`SoloLoSuyo`): dos capas. La lista no trae lo ajeno (`get_queryset`) y cada permiso (`has_*_permission`) lo vuelve a negar. El grupo dice QUÉ puede hacer; el panel dice SOBRE QUÉ.
- **Crear un instructor (etapa 36):** en Usuarios, el dueño marca a la persona (puede ser un alumno que ya tiene cuenta), elige la acción «Hacer instructor a los usuarios elegidos» y pulsa Ir. Eso la mete al equipo (`is_staff`) y al grupo. «Quitar el rol de instructor» hace lo contrario; sus cursos se conservan a su nombre hasta que el dueño los reasigne. Quien tenga otro grupo o un permiso propio no sale del equipo.
- La lista de usuarios muestra el **rol** (Dueño, Instructor o Alumno). El encabezado del panel dice «panel del dueño» o «panel del instructor» y usa el nombre del sitio de los ajustes (`config/panel.py`).

## Lo que no se probó
- Instructores trabajando a la vez en el mismo curso: no hay «coinstructores»; un curso tiene un solo instructor.
- El panel muestra «Curso con el ID “2” no existe» ante un curso ajeno: no confirma que exista, pero tampoco explica por qué.
