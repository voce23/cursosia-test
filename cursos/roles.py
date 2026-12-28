"""Los roles del panel: el dueño (superusuario, lo ve todo) y el instructor (un grupo de Django con permisos sobre el contenido).

Qué cursos ve cada instructor no lo decide el grupo sino el panel (`cursos/admin.py`): el grupo solo dice QUÉ puede hacer.
"""
from django.apps import apps as apps_globales

GRUPO_INSTRUCTOR = "Instructor"
# modelo → qué puede hacer el instructor con él. No puede borrar cursos, ni tocar usuarios ni los ajustes del sitio.
PERMISOS_INSTRUCTOR = {
    "curso": ("view", "add", "change"),
    "modulo": ("view", "add", "change", "delete"),
    "leccion": ("view", "add", "change", "delete"),
}


def crear_grupo_instructor(sender, using="default", apps=apps_globales, **kwargs):
    """Se corre después de cada `migrate`. El grupo se crea una sola vez: si el dueño le cambia los permisos en el panel, no se le deshacen.

    Usa los modelos del `apps` que entrega la migración (no los de siempre): así un `migrate` parcial, antes de que existan las
    tablas de `auth`, no falla; simplemente espera al siguiente.
    """
    try:
        Group, Permission = apps.get_model("auth", "Group"), apps.get_model("auth", "Permission")
    except LookupError:  # auth todavía no se migró
        return
    # los permisos de «cursos» ya existen: `auth` los crea en su propio post_migrate, que se registró antes que este
    grupo, creado = Group.objects.using(using).get_or_create(name=GRUPO_INSTRUCTOR)
    if creado:
        codigos = [f"{accion}_{modelo}" for modelo, acciones in PERMISOS_INSTRUCTOR.items() for accion in acciones]
        grupo.permissions.add(*Permission.objects.using(using).filter(content_type__app_label="cursos", codename__in=codigos))
