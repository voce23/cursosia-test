from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from .limites import segundos_de_espera


class ConLimite(ModelBackend):
    """El de siempre (usuario y contraseña), pero sin probar la contraseña de quien ya se pasó del límite de intentos.

    Está aquí, y no solo en el formulario de /entrar/, para que el panel (/admin/login/) y cualquier otro camino de entrada queden protegidos igual.
    Si estuviera bloqueado, la contraseña correcta tampoco serviría: si no, probar a la fuerza seguiría funcionando un intento después del límite.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is not None and segundos_de_espera("entrar", request, username or kwargs.get("username")):
            request._intento_bloqueado = True  # para que los fallos mientras está bloqueado no se anoten y la espera no se alargue sola
            raise PermissionDenied  # Django corta aquí: no se prueba ningún otro backend
        return super().authenticate(request, username=username, password=password, **kwargs)
