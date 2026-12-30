from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group

from cursos.roles import GRUPO_INSTRUCTOR

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    """Los usuarios, con su rol a la vista y dos acciones para darle o quitarle el rol de instructor."""

    list_display = ("username", "email", "rol", "is_active", "last_login")
    list_filter = ("is_active", "is_superuser", "groups")
    actions = ["hacer_instructor", "quitar_rol_de_instructor"]
    readonly_fields = UserAdmin.readonly_fields + ("acepto_terminos_el",)
    fieldsets = UserAdmin.fieldsets + (("Términos", {"fields": ("acepto_terminos_el",)}),)

    @admin.display(description="rol")
    def rol(self, usuario):
        if usuario.is_superuser:
            return "Dueño"
        if any(grupo.name == GRUPO_INSTRUCTOR for grupo in usuario.groups.all()):  # .all() usa lo que get_queryset ya trajo
            return "Instructor"
        return "Alumno"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups")

    @admin.action(description="Hacer instructor a los usuarios elegidos")
    def hacer_instructor(self, request, usuarios):
        grupo = Group.objects.get(name=GRUPO_INSTRUCTOR)
        hechos = 0
        for usuario in usuarios.filter(is_superuser=False):  # el dueño ya lo ve todo: no se le cambia nada
            usuario.is_staff = True  # sin «equipo» no entra al panel
            usuario.save(update_fields=["is_staff"])
            usuario.groups.add(grupo)
            hechos += 1
        self.message_user(request, f"{hechos} usuario(s) ahora son instructores. Solo verán sus propios cursos.", messages.SUCCESS)

    @admin.action(description="Quitar el rol de instructor a los usuarios elegidos")
    def quitar_rol_de_instructor(self, request, usuarios):
        grupo = Group.objects.get(name=GRUPO_INSTRUCTOR)
        hechos = 0
        for usuario in usuarios.filter(is_superuser=False):
            usuario.groups.remove(grupo)
            if not usuario.groups.exists() and not usuario.user_permissions.exists():  # sin ningún otro rol ni permiso, deja de ser del equipo
                usuario.is_staff = False
                usuario.save(update_fields=["is_staff"])
            hechos += 1
        self.message_user(request, f"{hechos} usuario(s) ya no son instructores.", messages.SUCCESS)
