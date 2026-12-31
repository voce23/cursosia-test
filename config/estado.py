"""«Estado del sitio» del panel del dueño (etapa 55; libro L6 cap. 10: una vista propia en el panel para ver la salud del sistema y sus alertas).

Dos cosas, ambas calculadas en el momento (nada se guarda):
  - `pendientes()`: lo que hoy necesita atención de una persona (comprobantes por revisar, correos que fallaron, mensajes sin leer) y cómo anda el sitio.
  - `lista_de_lanzamiento()`: lo que falta para abrir el sitio al público, mirando la configuración y los datos. Solo dice «listo» o «falta» y dónde
    se arregla: NUNCA muestra el valor de ningún ajuste (ni claves, ni contraseñas, ni direcciones de correo).
"""
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Min
from django.urls import reverse
from django.utils import timezone

HORAS_DE_ESPERA_QUE_YA_PREOCUPAN = 24


def _hace(fecha):
    """«hace 3 horas», «hace 2 días»."""
    segundos = max(0, int((timezone.now() - fecha).total_seconds()))
    if segundos < 3600:
        return f"hace {max(1, segundos // 60)} min"
    if segundos < 86400:
        horas = segundos // 3600
        return f"hace {horas} hora" + ("" if horas == 1 else "s")
    dias = segundos // 86400
    return f"hace {dias} día" + ("" if dias == 1 else "s")


def pendientes():
    """Lo que hoy necesita atención. Cada uno: título, cantidad, detalle, a dónde ir y si ya preocupa (`atencion`)."""
    from cuentas.models import Intento, Usuario
    from cursos.models import Curso, Inscripcion, Pedido
    from paginas.models import CorreoSaliente, MensajeContacto

    ahora = timezone.now()
    revision = Pedido.objects.filter(estado="en_revision")
    en_revision = revision.aggregate(n=Count("id"), mas_viejo=Min("comprobante_subido"))
    esperando = Pedido.objects.filter(estado="pendiente").count()
    fallidos = CorreoSaliente.objects.filter(estado="fallido")
    n_fallidos = fallidos.count()
    ultimo_fallo = fallidos.order_by("-creado").values_list("error", flat=True).first() or "sin detalle"
    sin_leer = MensajeContacto.objects.filter(leido=False).count()
    intentos = {fila["accion"]: fila["n"] for fila in Intento.objects.filter(creado__gte=ahora - timedelta(hours=24)).values("accion").annotate(n=Count("id"))}
    etiquetas = dict(Intento.ACCIONES)
    cola = []
    espera_larga = en_revision["mas_viejo"] is not None and ahora - en_revision["mas_viejo"] > timedelta(hours=HORAS_DE_ESPERA_QUE_YA_PREOCUPAN)
    cola.append({
        "titulo": "Comprobantes de pago por revisar", "cantidad": en_revision["n"],
        "detalle": (f"El más antiguo se subió {_hace(en_revision['mas_viejo'])}." if en_revision["mas_viejo"] else "Ninguno esperando."),
        "enlace": reverse("admin:cursos_pedido_changelist") + "?estado__exact=en_revision", "atencion": en_revision["n"] > 0,
        "urgente": espera_larga,
    })
    cola.append({
        "titulo": "Pedidos esperando que el alumno suba su comprobante", "cantidad": esperando, "detalle": "Solo informativo: el alumno todavía no pagó o no subió la foto.",
        "enlace": reverse("admin:cursos_pedido_changelist") + "?estado__exact=pendiente", "atencion": False, "urgente": False,
    })
    cola.append({
        "titulo": "Correos que fallaron", "cantidad": n_fallidos,
        "detalle": ("Último error: " + ultimo_fallo) if n_fallidos else "Ninguno. (Si nunca configuraste el correo, los avisos no salen y no aparecen aquí.)",
        "enlace": reverse("admin:paginas_correosaliente_changelist") + "?estado__exact=fallido", "atencion": n_fallidos > 0, "urgente": False,
    })
    cola.append({
        "titulo": "Mensajes de contacto sin leer", "cantidad": sin_leer, "detalle": "Los que escribieron desde la página de contacto.",
        "enlace": reverse("admin:paginas_mensajecontacto_changelist") + "?leido__exact=0", "atencion": sin_leer > 0, "urgente": False,
    })
    movimiento = [
        {"titulo": "Cuentas creadas en los últimos 7 días", "cantidad": Usuario.objects.filter(date_joined__gte=ahora - timedelta(days=7)).count()},
        {"titulo": "Inscripciones en los últimos 7 días", "cantidad": Inscripcion.objects.filter(creada__gte=ahora - timedelta(days=7)).count()},
        {"titulo": "Cursos publicados", "cantidad": Curso.objects.filter(publicado=True).count()},
    ]
    return {"cola": cola, "movimiento": movimiento, "intentos": [(etiquetas.get(a, a), n) for a, n in sorted(intentos.items())]}


def lista_de_lanzamiento():
    """Lo que falta para abrir el sitio al público: cada uno con si es obligatorio, si está listo y cómo se arregla."""
    from cursos.models import Curso
    from paginas.legales import PAGINAS, por_completar
    from paginas.models import AjustesSitio, Pagina

    ajustes = AjustesSitio.cargar()
    publicadas = {p.slug: p for p in Pagina.objects.filter(slug__in=[slug for slug, _, _ in PAGINAS], publicada=True)}
    items = []

    def item(texto, obligatorio, listo, como):
        items.append({"texto": texto, "obligatorio": obligatorio, "listo": bool(listo), "como": como})

    item("El correo del sitio está configurado (sin él no salen los avisos ni el enlace de «olvidé mi contraseña»)", True, settings.EMAIL_HOST,
         "En el archivo de entorno del servidor: EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD y DEFAULT_FROM_EMAIL (docs/CORREOS.md).")
    item("Hay un correo de contacto (los avisos del dueño llegan ahí)", True, ajustes.correo_contacto, "Ajustes del sitio → correo de contacto.")
    item("Hay un código QR de cobro cargado", True, ajustes.qr_pago, "Ajustes del sitio → Cobro: QR y transferencia.")
    item("Están los datos para la transferencia (banco, cuenta, titular)", True, ajustes.datos_transferencia.strip(), "Ajustes del sitio → Cobro: QR y transferencia.")
    for slug, titulo, _ in PAGINAS:
        pagina = publicadas.get(slug)
        if pagina is None:
            item(f"«{titulo}» está publicada", True, False, f"Páginas del sitio → Páginas → {titulo}: llenar los [COMPLETAR], revisarla con un abogado y marcar «Publicada» (docs/LEGAL.md).")
        else:
            item(f"«{titulo}» está publicada", True, not por_completar(pagina.contenido), f"Páginas del sitio → Páginas → {titulo}: todavía tiene partes por completar.")
    item("Hay al menos un curso publicado", True, Curso.objects.filter(publicado=True).exists(), "Cursos → Cursos: marcar «Publicado».")
    item("El sitio declara que se sirve por HTTPS (cookies seguras y HSTS)", True, settings.USAR_HTTPS, "Archivo de entorno: USAR_HTTPS=True (en el servidor: sudo sitio dominio … --cloudflare).")
    item("Se conoce la IP del visitante (sin ella no se limitan los intentos por IP)", True, settings.CABECERA_IP_CLIENTE, "Archivo de entorno: CABECERA_IP_CLIENTE=X-Real-IP (en el servidor: sudo sitio dominio … --cloudflare).")
    item("El modo de depuración está apagado", True, not settings.DEBUG, "Archivo de entorno: DEBUG=False.")
    item("El límite de intentos está encendido", True, settings.LIMITAR_INTENTOS, "Archivo de entorno: LIMITAR_INTENTOS=True (o quitarlo).")
    item("Te avisan por correo si el sitio tiene un error 500", False, settings.AVISOS_DE_ERRORES, "Archivo de entorno: AVISOS_DE_ERRORES=tu@correo (necesita el correo configurado).")
    item("La dirección pública del sitio está puesta (para los buscadores y los enlaces de los correos)", False, settings.SITIO_URL, "Archivo de entorno: SITIO_URL=https://tu-dominio.")
    item("Hay una descripción del sitio para los buscadores", False, ajustes.descripcion_sitio.strip(), "Ajustes del sitio → descripción del sitio.")
    obligatorios = [i for i in items if i["obligatorio"]]
    return {"items": items, "obligatorios_listos": sum(1 for i in obligatorios if i["listo"]), "obligatorios_total": len(obligatorios)}


def resumen_corto():
    """Lo que se ve en la portada del panel: tres números y cuánto falta para abrir el sitio."""
    from paginas.models import CorreoSaliente, MensajeContacto
    from cursos.models import Pedido

    lista = lista_de_lanzamiento()
    return {
        "en_revision": Pedido.objects.filter(estado="en_revision").count(),
        "correos_fallidos": CorreoSaliente.objects.filter(estado="fallido").count(),
        "sin_leer": MensajeContacto.objects.filter(leido=False).count(),
        "faltan": lista["obligatorios_total"] - lista["obligatorios_listos"],
    }
