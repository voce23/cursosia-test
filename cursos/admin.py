from django.contrib import admin
from django.db import models

from .models import Curso, Leccion, Modulo
from .widgets import ArchivoPrivado


class ModuloInline(admin.TabularInline):
    model = Modulo
    extra = 1
    show_change_link = True  # el enlace «Cambiar» lleva a la ficha del módulo, donde se agregan sus lecciones


class LeccionInline(admin.StackedInline):
    model = Leccion
    extra = 1
    formfield_overrides = {models.FileField: {"widget": ArchivoPrivado}}  # las guías son privadas: sin enlace hacia /media/


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "precio", "publicado", "actualizado")
    list_filter = ("publicado",)
    search_fields = ("titulo", "resumen")
    prepopulated_fields = {"slug": ("titulo",)}  # el panel escribe la dirección corta mientras escribes el título
    inlines = [ModuloInline]


@admin.register(Modulo)
class ModuloAdmin(admin.ModelAdmin):
    list_display = ("titulo", "curso", "orden")
    list_filter = ("curso",)
    search_fields = ("titulo",)
    inlines = [LeccionInline]
