from django.contrib.auth import views as vistas_de_django
from django.urls import path
from django.views.generic import TemplateView

from paginas.seo import sin_indexar

from . import views

app_name = "cuentas"

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("entrar/", sin_indexar(vistas_de_django.LoginView.as_view(template_name="cuentas/entrar.html", extra_context={"noindex": True})), name="entrar"),
    path("salir/", vistas_de_django.LogoutView.as_view(), name="salir"),
    path("cuenta/", views.mi_cuenta, name="mi_cuenta"),
    path("recuperar/", sin_indexar(views.RecuperarView.as_view()), name="recuperar"),
    path("recuperar/enviado/", sin_indexar(TemplateView.as_view(template_name="cuentas/recuperar_enviado.html", extra_context={"noindex": True})), name="recuperar_enviado"),
    path("recuperar/listo/", sin_indexar(TemplateView.as_view(template_name="cuentas/recuperar_listo.html", extra_context={"noindex": True})), name="recuperar_listo"),
    path("recuperar/<uidb64>/<token>/", sin_indexar(views.ConfirmarView.as_view()), name="recuperar_confirmar"),
]
