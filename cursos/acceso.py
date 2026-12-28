"""Quién puede entrar a las lecciones y descargar las guías de un curso (docs/INSCRIPCION.md)."""
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect

from .models import Inscripcion


def es_de_la_casa(usuario, curso):
    """El dueño (superusuario) y el instructor de ese curso: entran sin inscribirse, como vista previa. No gasta consulta."""
    return usuario.is_authenticated and (usuario.is_superuser or curso.instructor_id == usuario.pk)


def inscripcion_de(usuario, curso):
    """La inscripción de esta persona en este curso, o None. Un anónimo no gasta consulta."""
    if not usuario.is_authenticated:
        return None
    return Inscripcion.objects.filter(alumno=usuario, curso=curso).first()


def exigir_acceso(request, curso):
    """Devuelve (respuesta, inscripcion). Con acceso, `respuesta` es None; si no, es la que manda a la persona a donde corresponde.

    Pueden entrar el dueño, el instructor de ese curso y quien esté inscrito (la inscripción es None para el dueño y el instructor).
    Un anónimo va a entrar y vuelve a donde estaba. Quien ya entró pero no está inscrito vuelve a la página del curso, con un aviso.
    """
    inscripcion = inscripcion_de(request.user, curso)
    if inscripcion is not None or es_de_la_casa(request.user, curso):
        return None, inscripcion
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path()), None
    messages.info(request, "Para ver las lecciones y descargar las guías, primero inscríbete en el curso.")
    return redirect(curso.get_absolute_url()), None
