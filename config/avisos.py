"""Aviso por correo cuando el sitio tiene un error 500 (etapa 55; docs/MONITOREO.md; libro L6 cap. 15, «ADMINS and MANAGERS»).

El libro usa `ADMINS` con el manejador de Django (`AdminEmailHandler`). Aquí es propio porque ese manda el INFORME COMPLETO de la petición: las cookies
(la sesión de quien tuvo el error), los datos del formulario y las cabeceras. Este solo manda lo necesario para saber qué pasó:
  - cuándo, el método y la dirección (sin lo que va después del «?», y los enlaces secretos de /recuperar/ tapados);
  - el número de usuario (nunca su nombre ni su correo), si había sesión;
  - el tipo de error y su traza (sin los valores de las variables), recortada.
No bloquea la respuesta (el correo sale en otro hilo: con EMAIL_TIMEOUT de 10 s, un servidor de correo lento retrasaría el error 500) y no inunda
la bandeja: un aviso cada 10 minutos por proceso, que dice cuántos errores se callaron entre uno y otro. A quién le llega: AVISOS_DE_ERRORES (.env).
"""
import logging
import sys
import threading
import time
import traceback

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

PAUSA = 600  # segundos entre un aviso y el siguiente
LARGO_MAXIMO_DE_LA_TRAZA = 6000
LARGO_MAXIMO_DEL_MENSAJE = 300


def ruta_segura(ruta):
    """La dirección sin nada secreto: el enlace de /recuperar/<código>/<clave>/ lleva la clave para cambiar una contraseña."""
    return "/recuperar/…" if ruta.startswith("/recuperar/") and ruta.count("/") > 2 else ruta


def _enviar(asunto, cuerpo, destinatarios):
    try:
        EmailMessage(asunto, cuerpo, from_email=settings.DEFAULT_FROM_EMAIL, to=list(destinatarios)).send(fail_silently=False)
    except Exception as error:  # el aviso nunca debe romper nada: si no sale, queda en el registro del servidor
        print(f"AVISO: no se pudo mandar el correo del error 500: {error}", file=sys.stderr)


class AvisoDeErrores(logging.Handler):
    EN_HILO = True  # las pruebas lo apagan para ver el correo en el momento

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._ultimo = None
        self._callados = 0

    def emit(self, record):
        try:
            destinatarios = settings.AVISOS_DE_ERRORES
            if not destinatarios:
                return
            ahora = time.monotonic()
            if self._ultimo is not None and ahora - self._ultimo < PAUSA:
                self._callados += 1
                return
            callados, self._ultimo, self._callados = self._callados, ahora, 0
            asunto, cuerpo = self._redactar(record, callados)
            if self.EN_HILO:
                threading.Thread(target=_enviar, args=(asunto, cuerpo, destinatarios), daemon=True).start()
            else:
                _enviar(asunto, cuerpo, destinatarios)
        except Exception:
            self.handleError(record)

    @staticmethod
    def _redactar(record, callados):
        peticion = getattr(record, "request", None)
        metodo = getattr(peticion, "method", "?")
        ruta = ruta_segura(getattr(peticion, "path", "?"))
        sitio = peticion.get_host() if peticion is not None and hasattr(peticion, "get_host") else "el sitio"
        try:
            usuario = getattr(peticion, "user", None)
            quien = f"usuario n.º {usuario.pk}" if usuario is not None and getattr(usuario, "is_authenticated", False) else "sin sesión"
        except Exception:  # saber quién era consulta la base de datos (la sesión): si es la base la que falló, ese mismo error NO debe impedir el aviso
            quien = "no se pudo saber (probablemente la base de datos no contesta)"
        tipo = mensaje = traza = "(no hay detalle)"
        if record.exc_info and record.exc_info[0] is not None:
            tipo = record.exc_info[0].__name__
            mensaje = str(record.exc_info[1])[:LARGO_MAXIMO_DEL_MENSAJE]
            traza = "".join(traceback.format_exception(*record.exc_info))[-LARGO_MAXIMO_DE_LA_TRAZA:]
        codigo = getattr(record, "status_code", 500)  # Django lo anota en cada error de pedido: 500, o 503 (por ejemplo /salud/ con la base caída)
        asunto = f"[{sitio}] Error {codigo}: {metodo} {ruta}"[:120]
        lineas = [
            f"Pasó un error en {sitio}.", "",
            f"Cuándo:   {timezone.localtime():%d/%m/%Y %H:%M:%S}",
            f"Pedido:   {metodo} {ruta}",
            f"Quién:    {quien}",
            f"Error:    {tipo}: {mensaje}", "",
        ]
        if callados:
            lineas += [f"Desde el último aviso hubo {callados} error(es) más que no se mandaron (uno cada 10 minutos, para no llenar tu correo).", ""]
        lineas += ["Traza (sin los valores de las variables):", traza, "",
                   "El detalle completo está en el registro del servidor: journalctl -u sitio-<nombre> -n 100"]
        return asunto, "\n".join(lineas)
