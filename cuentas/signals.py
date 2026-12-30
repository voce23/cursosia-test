from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.dispatch import receiver

from .limites import olvidar, registrar


@receiver(user_login_failed)
def anotar_contrasena_equivocada(sender, credentials, request=None, **kwargs):
    """Cada contraseña equivocada cuenta, venga de /entrar/ o del panel. Lo que se rechazó por estar bloqueado, no."""
    if request is None or getattr(request, "_intento_bloqueado", False):
        return
    registrar("entrar", request, credentials.get("username"))


@receiver(user_logged_in)
def entrar_bien_borra_los_fallos_del_usuario(sender, request, user, **kwargs):
    """Quien entra bien parte de cero en su propio contador (el contador por IP no se toca: ver limites.olvidar)."""
    olvidar("entrar", user.get_username())
