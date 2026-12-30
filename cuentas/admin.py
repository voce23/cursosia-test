from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied
from django.db.models import Q

from cursos.roles import GRUPO_INSTRUCTOR

from .limites import clave_de, ip_normalizada
from .models import Intento, Usuario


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


@admin.register(Intento)
class IntentoAdmin(admin.ModelAdmin):
    """Los intentos que cuentan para el límite (cuentas/limites.py). Solo el dueño: ve quién está tropezando y puede desbloquear a alguien."""

    list_display = ("creado", "accion", "ip", "huella")
    list_filter = ("accion",)
    date_hierarchy = "creado"
    actions = ["desbloquear"]
    search_help_text = "Escribe un usuario, un correo o una IP completa."

    @admin.display(description="huella del usuario o correo")
    def huella(self, intento):
        return intento.clave[:8] + "…" if intento.clave else "—"

    def get_search_results(self, request, queryset, search_term):
        """El usuario o el correo no está guardado (solo su huella): se busca la huella de lo que escribió el dueño. También acepta una IP."""
        termino = search_term.strip()
        if not termino:
            return queryset, False
        filtro = Q(clave=clave_de(termino))
        ip = ip_normalizada(termino)
        if ip:
            filtro |= Q(ip=ip)
        return queryset.filter(filtro), False

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser

    @admin.action(description="Desbloquear: borrar todos los intentos de estos usuarios, correos e IP", permissions=["delete"])
    def desbloquear(self, request, intentos):
        if not request.user.is_superuser:  # el permiso solo decide si la acción se ofrece: se vuelve a comprobar al ejecutarla
            raise PermissionDenied
        claves = set(intentos.exclude(clave="").values_list("clave", flat=True))
        ips = set(intentos.exclude(ip=None).values_list("ip", flat=True))
        borrados, _ = Intento.objects.filter(Q(clave__in=claves) | Q(ip__in=ips)).delete()
        self.message_user(request, f"Listo: se borraron {borrados} intento(s); esas personas ya pueden volver a intentar.", messages.SUCCESS)
