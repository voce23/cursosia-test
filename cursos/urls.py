from django.urls import path

from . import views, views_pagos

app_name = "cursos"

urlpatterns = [
    path("cursos/", views.catalogo, name="catalogo"),
    path("cursos/<slug:slug>/", views.detalle, name="detalle"),
    path("cursos/<slug:slug>/portada/", views.portada, name="portada"),
    path("cursos/<slug:slug>/inscribirse/", views.inscribirse, name="inscribirse"),
    path("cursos/<slug:slug>/comprar/", views_pagos.comprar, name="comprar"),
    path("cursos/<slug:slug>/leccion/<int:pk>/", views.leccion, name="leccion"),
    path("cursos/<slug:slug>/leccion/<int:pk>/completar/", views.completar, name="completar"),
    path("cursos/<slug:slug>/leccion/<int:pk>/guia/<slug:formato>/", views.descargar_guia, name="guia"),
    path("pedidos/<int:pk>/", views_pagos.pagina_del_pedido, name="pedido"),
    path("pedidos/<int:pk>/subir/", views_pagos.pedido_subir, name="pedido_subir"),
    path("pedidos/<int:pk>/comprobante/", views_pagos.pedido_comprobante, name="pedido_comprobante"),
    path("pedidos/<int:pk>/qr/", views_pagos.pedido_qr, name="pedido_qr"),
]
