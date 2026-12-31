from django.contrib.sitemaps.views import sitemap
from django.urls import path
from django.views.decorators.cache import cache_control

from . import views
from .sitemaps import MAPAS

app_name = "paginas"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("p/<slug:slug>/", views.pagina, name="pagina"),
    path("preguntas/", views.preguntas, name="preguntas"),
    path("contacto/", views.contacto, name="contacto"),
    path("logo/", views.logo, name="logo"),
    path("salud/", views.salud, name="salud"),
    path("robots.txt", views.robots, name="robots"),
    path("sitemap.xml", cache_control(public=True, max_age=60 * 60)(sitemap), {"sitemaps": MAPAS}, name="sitemap"),
]
