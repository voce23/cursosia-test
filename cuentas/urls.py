from django.contrib.auth import views as vistas_de_django
from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("entrar/", vistas_de_django.LoginView.as_view(template_name="cuentas/entrar.html"), name="entrar"),
    path("salir/", vistas_de_django.LogoutView.as_view(), name="salir"),
    path("cuenta/", views.mi_cuenta, name="mi_cuenta"),
]
