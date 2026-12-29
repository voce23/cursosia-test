from django.contrib.auth import views as vistas_de_django
from django.urls import path

from paginas.seo import sin_indexar

from . import views

app_name = "cuentas"

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("entrar/", sin_indexar(vistas_de_django.LoginView.as_view(template_name="cuentas/entrar.html", extra_context={"noindex": True})), name="entrar"),
    path("salir/", vistas_de_django.LogoutView.as_view(), name="salir"),
    path("cuenta/", views.mi_cuenta, name="mi_cuenta"),
]
