from django.apps import AppConfig
from django.db.models.signals import post_migrate


class CursosConfig(AppConfig):
    name = 'cursos'
    verbose_name = "Cursos"

    def ready(self):
        from .roles import crear_grupo_instructor

        post_migrate.connect(crear_grupo_instructor, sender=self, dispatch_uid="cursos.crear_grupo_instructor")
