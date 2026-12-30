"""Límite de intentos (etapa 50; docs/SEGURIDAD.md): frena las contraseñas probadas a la fuerza, el correo de «recuperar contraseña» usado como
bomba, las cuentas falsas y el spam del formulario de contacto.

Cada intento que cuenta queda en la tabla `Intento` (la acción, quién lo hizo y cuándo). Para saber si algo está bloqueado se cuentan los intentos
de la ventana de tiempo (`settings.LIMITES_DE_INTENTOS`): por usuario o correo y por dirección IP. Lo que se bloquea no se registra: la espera no
se alarga sola. Funciones sueltas, sin vistas.

«Quién» es doble: un usuario o correo (lo que la persona escribió; se guarda su huella, nunca el texto: más de una persona pega su contraseña en
el cuadro del usuario) y la IP. Sin IP conocida no se limita por IP (ver `ip_del_cliente`): compartir un solo contador entre todos bloquearía a todos.
"""
import hashlib
import hmac
import ipaddress
import math
import unicodedata
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import Intento

# Cuánto tiempo se guarda un intento. Más que la ventana más larga (1 hora): nada que cuente se borra antes de tiempo.
RETENCION = timedelta(hours=24)


def ip_del_cliente(request):
    """La IP de quien hace el pedido, o None si no se puede saber con seguridad.

    Detrás de Cloudflare y nginx, `REMOTE_ADDR` no es el visitante (es nginx, o vacío si se habla por un socket): la IP verdadera viene en la cabecera
    que Cloudflare pone (`CF-Connecting-IP`), que se nombra en `CABECERA_IP_CLIENTE`. Esa cabecera solo se puede creer si el pedido PASÓ por
    Cloudflare; por eso no se mira si no se pidió. Una IPv6 se agrupa por su bloque /64 (cada conexión doméstica recibe uno entero).
    """
    candidatas = []
    if settings.CABECERA_IP_CLIENTE:
        candidatas.append(request.META.get("HTTP_" + settings.CABECERA_IP_CLIENTE.upper().replace("-", "_"), ""))
    candidatas.append(request.META.get("REMOTE_ADDR", ""))
    for candidata in candidatas:
        ip = ip_normalizada(candidata)
        if ip:
            return ip
    return None


def ip_normalizada(texto):
    """Una IP escrita como texto, en la forma en que se guarda (una IPv6, por su bloque /64); None si no es una IP."""
    try:
        ip = ipaddress.ip_address((texto or "").strip())
    except ValueError:
        return None
    if ip.version == 6:
        return str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address)
    return str(ip)


def clave_de(texto):
    """La huella de un usuario o correo (sin importar mayúsculas ni espacios), o None si no escribió nada."""
    normalizado = unicodedata.normalize("NFKC", texto or "").strip().casefold()
    if not normalizado:
        return None
    return hmac.new(settings.SECRET_KEY.encode(), normalizado.encode(), hashlib.sha256).hexdigest()


def registrar(accion, request, identificador=None):
    """Anota un intento. No hace nada si los límites están apagados (`LIMITAR_INTENTOS`)."""
    if not settings.LIMITAR_INTENTOS:
        return
    Intento.objects.filter(creado__lt=timezone.now() - RETENCION).delete()
    Intento.objects.create(accion=accion, clave=clave_de(identificador) or "", ip=ip_del_cliente(request))


def _espera(fechas, maximo, ventana, ahora):
    """Segundos hasta que quede por debajo del máximo (0 si ya lo está): hay que esperar a que venza el intento que sobra."""
    if maximo is None or len(fechas) < maximo:
        return 0
    vence = fechas[len(fechas) - maximo] + timedelta(seconds=ventana)
    return max(1, math.ceil((vence - ahora).total_seconds()))


def segundos_de_espera(accion, request, identificador=None):
    """Cuántos segundos debe esperar esta persona para volver a intentar `accion`; 0 si puede hacerlo ya."""
    if not settings.LIMITAR_INTENTOS:
        return 0
    ventana, por_clave, por_ip = settings.LIMITES_DE_INTENTOS[accion]
    ahora = timezone.now()
    desde = ahora - timedelta(seconds=ventana)
    intentos = Intento.objects.filter(accion=accion, creado__gte=desde).order_by("creado")
    esperas = []
    clave = clave_de(identificador)
    if clave and por_clave is not None:
        esperas.append(_espera(list(intentos.filter(clave=clave).values_list("creado", flat=True)), por_clave, ventana, ahora))
    ip = ip_del_cliente(request)
    if ip and por_ip is not None:
        esperas.append(_espera(list(intentos.filter(ip=ip).values_list("creado", flat=True)), por_ip, ventana, ahora))
    return max(esperas, default=0)


def dicho_para_una_persona(segundos):
    """«menos de un minuto», «5 minutos», «1 hora»…"""
    if segundos <= 60:
        return "menos de un minuto"
    minutos = math.ceil(segundos / 60)
    if minutos < 60:
        return f"{minutos} minutos"
    horas = math.ceil(minutos / 60)
    return "1 hora" if horas == 1 else f"{horas} horas"


def olvidar(accion, identificador):
    """Quita los intentos de este usuario o correo de SU contador (al entrar bien, los fallos anteriores ya no cuentan).

    Las filas se quedan, sin la huella: siguen contando para la IP. Si se borraran, entrar bien a una cuenta propia limpiaría los fallos hechos
    desde esa IP y se podría seguir probando contraseñas sin que el límite por IP llegara nunca.
    """
    clave = clave_de(identificador)
    if clave:
        Intento.objects.filter(accion=accion, clave=clave).update(clave="")
