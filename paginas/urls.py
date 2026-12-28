from django.urls import path

from . import views

app_name = "paginas"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("p/<slug:slug>/", views.pagina, name="pagina"),
    path("preguntas/", views.preguntas, name="preguntas"),
    path("contacto/", views.contacto, name="contacto"),
    path("logo/", views.logo, name="logo"),
]
