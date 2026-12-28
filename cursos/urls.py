from django.urls import path

from . import views

app_name = "cursos"

urlpatterns = [
    path("cursos/", views.catalogo, name="catalogo"),
    path("cursos/<slug:slug>/", views.detalle, name="detalle"),
    path("cursos/<slug:slug>/inscribirse/", views.inscribirse, name="inscribirse"),
    path("cursos/<slug:slug>/leccion/<int:pk>/", views.leccion, name="leccion"),
    path("cursos/<slug:slug>/leccion/<int:pk>/completar/", views.completar, name="completar"),
    path("cursos/<slug:slug>/leccion/<int:pk>/guia/<slug:formato>/", views.descargar_guia, name="guia"),
]
