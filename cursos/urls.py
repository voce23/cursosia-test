from django.urls import path

from . import views

app_name = "cursos"

urlpatterns = [
    path("cursos/", views.catalogo, name="catalogo"),
    path("cursos/<slug:slug>/", views.detalle, name="detalle"),
]
