"""Recorrido de lanzamiento (etapa 56; docs/LANZAMIENTO.md): el camino COMPLETO de un alumno por el sitio, como lo haría una persona.

Registrarse, inscribirse en un curso gratis, ver su lección y marcarla, comprar un curso de pago, subir el comprobante y, si se le dan las credenciales
del dueño, aprobar el pago y comprobar que el alumno entra al curso. Además comprueba lo que NO debe pasar: otra persona no ve el pedido, un anónimo
no ve la lección.

¡CREA DATOS! Una cuenta de prueba, una inscripción y un pedido (un pedido protege a su alumno y a su curso: no se pueden borrar desde el panel sin
antes borrar el pedido). Por eso exige `--crear-datos-de-prueba`: úsalo en una máquina de prueba o en el sitio real SOLO si sabes qué dejas.

Uso, con el entorno activo:
  python recorrido_alumno.py http://127.0.0.1:8080 --host lms-vm.test --https --crear-datos-de-prueba
  CURSOSIA_DUENO=dueno CURSOSIA_DUENO_CLAVE=… python recorrido_alumno.py … --crear-datos-de-prueba    (con el paso del dueño)
Las credenciales del dueño van por variables de entorno (nunca por la línea de comandos, que queda en el historial). Solo hace pedidos a la dirección dada.
Termina con 1 si algo falla.
"""
import argparse
import http.client
import os
import re
import secrets
import struct
import sys
import zlib
from urllib.parse import urlencode, urlparse

OK, FALLA, AVISO = "OK    ", "FALLA ", "AVISO "
resultados = []


def anotar(estado, texto):
    resultados.append(estado)
    print(f"{estado} {texto}")


def comprobar(condicion, texto, si_falla=""):
    anotar(OK if condicion else FALLA, texto + ("" if condicion or not si_falla else f"  [{si_falla}]"))
    return bool(condicion)


def png_diminuto(ancho=24, alto=16, color=(51, 102, 204)):
    """Un PNG de verdad (sin Pillow): una imagen de un solo color."""
    def trozo(tipo, datos):
        cuerpo = tipo + datos
        return struct.pack(">I", len(datos)) + cuerpo + struct.pack(">I", zlib.crc32(cuerpo) & 0xFFFFFFFF)
    filas = b"".join(b"\x00" + bytes(color) * ancho for _ in range(alto))
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)) + trozo(b"IDAT", zlib.compress(filas)) + trozo(b"IEND", b"")


class Respuesta:
    def __init__(self, estado, cabeceras, cuerpo):
        self.estado, self.cabeceras, self.cuerpo = estado, cabeceras, cuerpo

    @property
    def texto(self):
        return self.cuerpo.decode("utf-8", errors="replace")

    @property
    def destino(self):
        return self.cabeceras.get("location", "")


class Navegador:
    """Una persona con su propio juego de cookies. No sigue redirecciones solo: así se ve a dónde manda el sitio."""

    def __init__(self, direccion, host=None, https=False):
        partes = urlparse(direccion)
        self.servidor, self.puerto, self.https = partes.hostname, partes.port or 80, https
        self.host = host or partes.netloc
        self.cookies = {}

    def _cabeceras(self, extra=None):
        c = {"Host": self.host, "Accept-Encoding": "identity", "User-Agent": "recorrido_alumno/1"}
        if self.https:
            c["X-Forwarded-Proto"] = "https"
            c["Origin"] = f"https://{self.host}"
            c["Referer"] = f"https://{self.host}/"
        if self.cookies:
            c["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        c.update(extra or {})
        return c

    def pedir(self, ruta, datos=None, archivos=None):
        """GET, o POST si hay `datos`. Con `archivos` ({campo: (nombre, bytes, tipo)}) el envío es multipart, como un formulario con archivos."""
        cuerpo, extra, metodo = None, {}, "GET"
        if datos is not None or archivos:
            metodo = "POST"
            datos = dict(datos or {})
            if "csrfmiddlewaretoken" not in datos and "csrftoken" in self.cookies:
                datos["csrfmiddlewaretoken"] = self.cookies["csrftoken"]
            if archivos:
                limite = "----recorrido" + secrets.token_hex(8)
                trozos = [f'--{limite}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in datos.items()]
                for campo, (nombre, contenido, tipo) in archivos.items():
                    trozos.append(f'--{limite}\r\nContent-Disposition: form-data; name="{campo}"; filename="{nombre}"\r\nContent-Type: {tipo}\r\n\r\n'.encode() + contenido + b"\r\n")
                cuerpo = b"".join(trozos) + f"--{limite}--\r\n".encode()
                extra["Content-Type"] = f"multipart/form-data; boundary={limite}"
            else:
                cuerpo = urlencode(datos).encode()
                extra["Content-Type"] = "application/x-www-form-urlencoded"
            extra["Referer"] = f"{'https' if self.https else 'http'}://{self.host}{ruta}"
        conexion = http.client.HTTPConnection(self.servidor, self.puerto, timeout=30)
        try:
            conexion.request(metodo, ruta, body=cuerpo, headers=self._cabeceras(extra))
            r = conexion.getresponse()
            datos_respuesta = r.read()
            cabeceras = {k.lower(): v for k, v in r.getheaders()}
            for k, v in r.getheaders():
                if k.lower() == "set-cookie":
                    nombre, _, resto = v.partition("=")
                    valor = resto.split(";", 1)[0]
                    if "max-age=0" in v.lower() or valor == "":
                        self.cookies.pop(nombre, None)
                    else:
                        self.cookies[nombre] = valor
            return Respuesta(r.status, cabeceras, datos_respuesta)
        finally:
            conexion.close()

    def ver(self, ruta):
        """GET que sigue las redirecciones (hasta 5)."""
        r = self.pedir(ruta)
        for _ in range(5):
            if r.estado not in (301, 302, 303) or not r.destino:
                break
            r = self.pedir(urlparse(r.destino).path + (f"?{urlparse(r.destino).query}" if urlparse(r.destino).query else ""))
        return r


def token(r):
    encontrado = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', r.texto)
    return encontrado.group(1) if encontrado else ""


def primer_enlace(html, patron):
    encontrado = re.search(patron, html)
    return encontrado.group(1) if encontrado else None


def registrar(direccion, host, https, nombre):
    """Una cuenta nueva por el formulario de siempre. Devuelve (navegador, contraseña) o (None, None)."""
    persona = Navegador(direccion, host, https)
    clave = "Aa1-" + secrets.token_urlsafe(14)
    formulario = persona.pedir("/registro/")
    if formulario.estado != 200:
        comprobar(False, f"/registro/ → {formulario.estado}")
        return None, None
    r = persona.pedir("/registro/", {"username": nombre, "email": f"{nombre}@example.com", "password1": clave, "password2": clave, "acepto": "on"})
    if not comprobar(r.estado == 302 and "sessionid" in persona.cookies, f"crear la cuenta «{nombre}» entra de una vez (302 y sesión)", f"dio {r.estado}"):
        return None, None
    return persona, clave


def recorrer(direccion, host=None, https=False, dueno=None, clave_dueno=None):
    print(f"Recorrido de un alumno en {direccion} (Host: {host or '(el mismo)'}){' como si llegara por HTTPS' if https else ''}\n")
    sufijo = secrets.token_hex(3)
    anonimo = Navegador(direccion, host, https)

    print("== El catálogo")
    catalogo = anonimo.pedir("/cursos/")
    comprobar(catalogo.estado == 200, f"/cursos/ → {catalogo.estado}")
    enlaces = re.findall(r'href="(/cursos/[a-z0-9-]+/)"', catalogo.texto)
    gratis = pago = None
    for enlace in dict.fromkeys(enlaces):
        pagina = anonimo.pedir(enlace)
        if pagina.estado != 200:
            continue
        if "inscríbete gratis" in pagina.texto and gratis is None:  # lo que ve un anónimo en un curso gratis
            gratis = (enlace, pagina)
        elif "Inicia sesión para comprar" in pagina.texto and pago is None:  # y en uno de pago
            pago = (enlace, pagina)
    if gratis is None:
        anotar(AVISO, "no hay un curso gratis publicado: se salta la parte del curso gratis")
    if pago is None:
        anotar(AVISO, "no hay un curso de pago publicado: se salta la parte de la compra")

    jefe, leccion_pago = None, None
    if dueno and clave_dueno:
        jefe = Navegador(direccion, host, https)
        pagina_entrar = jefe.pedir("/entrar/")
        entro = jefe.pedir("/entrar/", {"username": dueno, "password": clave_dueno, "csrfmiddlewaretoken": token(pagina_entrar)})
        if not comprobar(entro.estado == 302 and "sessionid" in jefe.cookies, "el dueño entra con sus credenciales", f"dio {entro.estado}: revisa el usuario y la clave (¿bloqueado por demasiados intentos?)"):
            jefe = None
        elif pago:  # el dueño ve las lecciones sin comprar: así se conoce la dirección de la lección del curso de pago
            leccion_pago = primer_enlace(jefe.ver(pago[0]).texto, r'href="(/cursos/[a-z0-9-]+/leccion/\d+/)"')

    print("\n== Crear la cuenta")
    alumno, clave = registrar(direccion, host, https, f"prueba-{sufijo}")
    if alumno is None:
        return
    r = alumno.ver("/cuenta/")
    comprobar(r.estado == 200 and f"prueba-{sufijo}" in r.texto, "«Mi cuenta» muestra a la persona que acaba de registrarse")
    anotar(OK if "/entrar/" in anonimo.pedir("/cuenta/").destino else FALLA, "un anónimo que pide «Mi cuenta» va a entrar")

    if gratis:
        enlace, pagina = gratis
        print(f"\n== Un curso gratis ({enlace})")
        r = alumno.pedir(enlace + "inscribirse/", {})
        comprobar(r.estado == 302, "«Inscribirme gratis» (POST) deja inscrita a la persona", f"dio {r.estado}")
        curso = alumno.ver(enlace)
        leccion = primer_enlace(curso.texto, r'href="(/cursos/[a-z0-9-]+/leccion/\d+/)"')
        if comprobar(leccion, "la página del curso enlaza a su primera lección"):
            anonimo_en_leccion = anonimo.pedir(leccion)
            comprobar(anonimo_en_leccion.estado == 302 and "/entrar/" in anonimo_en_leccion.destino, "un anónimo NO ve la lección (lo manda a entrar)", f"dio {anonimo_en_leccion.estado}")
            vista = alumno.ver(leccion)
            comprobar(vista.estado == 200 and "Marcar como completada" in vista.texto, "la inscrita ve su lección con el botón de marcar como completada", f"dio {vista.estado}")
            r = alumno.pedir(leccion + "completar/", {"marcar": "si"})
            comprobar(r.estado == 302, "marcar la lección como completada (POST)", f"dio {r.estado}")
            despues = alumno.ver(leccion)
            comprobar("Marcar como pendiente" in despues.texto, "la lección queda marcada como completada")
            comprobar("Mis cursos" in alumno.ver("/cuenta/").texto, "«Mi cuenta» lista sus cursos")

    pedido_url = None
    if pago:
        enlace, pagina = pago
        print(f"\n== Un curso de pago ({enlace})")
        ya_dentro = alumno.ver(enlace)
        comprobar("Comprar este curso" in ya_dentro.texto, "con sesión, la página del curso ofrece «Comprar este curso»")
        sin_comprar = alumno.pedir(enlace + "comprar/")
        comprobar(sin_comprar.estado == 405, "«Comprar» con GET no crea nada (405)", f"dio {sin_comprar.estado}")
        r = alumno.pedir(enlace + "comprar/", {})
        pedido_url = r.destino if r.estado == 302 else None
        if comprobar(pedido_url and "/pedidos/" in pedido_url, "«Comprar» (POST) crea el pedido y lleva a su página", f"dio {r.estado} → {r.destino}"):
            pedido_url = urlparse(pedido_url).path
            pagina_pedido = alumno.ver(pedido_url)
            codigo = re.search(r"PED-\d{6}", pagina_pedido.texto)
            comprobar(pagina_pedido.estado == 200 and codigo, "el pedido muestra su código para la glosa del pago (PED-000000)")
            otra = alumno.pedir(enlace + "comprar/", {})
            comprobar(otra.estado == 302 and urlparse(otra.destino).path == pedido_url, "pulsar «Comprar» otra vez devuelve el mismo pedido (no duplica)")
            sin_archivo = alumno.pedir(pedido_url + "subir/", {}, archivos={"comprobante": ("vacio.txt", b"esto no es una imagen", "text/plain")})
            comprobar("en revisión" not in alumno.ver(pedido_url).texto.lower(), "un archivo que no es una imagen o PDF se rechaza", f"dio {sin_archivo.estado}")
            r = alumno.pedir(pedido_url + "subir/", {}, archivos={"comprobante": ("comprobante.png", png_diminuto(), "image/png")})
            comprobar(r.estado == 302, "subir una foto de comprobante (POST con archivo)", f"dio {r.estado}")
            despues = alumno.ver(pedido_url)
            comprobar("revisión" in despues.texto.lower(), "el pedido queda «en revisión»")
            ver_comprobante = alumno.pedir(pedido_url + "comprobante/")
            comprobar(ver_comprobante.estado == 200 and ver_comprobante.cuerpo[:8] == b"\x89PNG\r\n\x1a\n", "el alumno ve su propio comprobante (el mismo PNG)")

            print("\n== Lo que NO debe pasar")
            curioso, _ = registrar(direccion, host, https, f"curioso-{sufijo}")
            if curioso:
                comprobar(curioso.pedir(pedido_url).estado == 404, "otra persona con cuenta NO ve el pedido (404, no 403: no se sabe que existe)")
                comprobar(curioso.pedir(pedido_url + "comprobante/").estado == 404, "otra persona NO ve el comprobante (404)")
            comprobar(anonimo.pedir(pedido_url).estado == 302, "un anónimo NO ve el pedido (lo manda a entrar)")
            comprobar(anonimo.pedir(pedido_url + "comprobante/").estado == 302, "un anónimo NO ve el comprobante")
            if leccion_pago:
                r = alumno.pedir(leccion_pago)
                comprobar(r.estado == 302, "sin pago aprobado, la lección del curso de pago NO se abre (vuelve al curso)", f"dio {r.estado}")
            else:
                anotar(AVISO, "sin las credenciales del dueño no se conoce la lección del curso de pago: no se prueba que sin pago no se abre")

    print("\n== El dueño aprueba el pago")
    if not (dueno and clave_dueno):
        anotar(AVISO, "sin CURSOSIA_DUENO y CURSOSIA_DUENO_CLAVE no se prueba la aprobación (ni lo que ve el alumno después)")
    elif not pedido_url:
        anotar(AVISO, "no hubo pedido que aprobar")
    elif jefe is not None:
        numero = re.search(r"/pedidos/(\d+)/", pedido_url).group(1)
        ficha = jefe.ver(f"/admin/cursos/pedido/{numero}/change/")
        comprobar(ficha.estado == 200 and "comprobante" in ficha.texto.lower(), "el dueño abre la ficha del pedido en el panel", f"dio {ficha.estado}")
        r = jefe.pedir(f"/admin/cursos/pedido/{numero}/change/", {"decision": "aprobar", "motivo_rechazo": "", "_save": "Guardar", "csrfmiddlewaretoken": token(ficha)})
        comprobar(r.estado == 302, "el dueño aprueba el pago (POST en el panel)", f"dio {r.estado}")
        aprobado = alumno.ver(pedido_url)
        comprobar("aprobado" in aprobado.texto.lower(), "el alumno ve su pedido «aprobado»")
        if leccion_pago:
            r = alumno.pedir(leccion_pago)
            comprobar(r.estado == 200, "con el pago aprobado, el alumno ENTRA a la lección del curso de pago", f"dio {r.estado}")
    fallas = resultados.count(FALLA)
    print(f"\nResumen: {resultados.count(OK)} bien, {resultados.count(AVISO)} avisos, {fallas} fallas")
    print("Nota: este recorrido no mira los correos (hace falta un servidor de correo de prueba) ni lo que se ve en un navegador.")


def main(argv=None):
    analizador = argparse.ArgumentParser(description="El camino completo de un alumno por el sitio (CREA una cuenta, una inscripción y un pedido de prueba).")
    analizador.add_argument("url", help="la dirección base, por ejemplo http://127.0.0.1:8080")
    analizador.add_argument("--host", help="el dominio con el que se pide (si la dirección es una IP)")
    analizador.add_argument("--https", action="store_true", help="pedir como si llegara por HTTPS (cabecera X-Forwarded-Proto)")
    analizador.add_argument("--crear-datos-de-prueba", action="store_true", help="obligatorio: confirmas que sabes que se crean datos")
    argumentos = analizador.parse_args(argv)
    if not argumentos.crear_datos_de_prueba:
        print("Este recorrido CREA datos (una cuenta de prueba, una inscripción y un pedido). Si es lo que quieres, agrega --crear-datos-de-prueba.")
        return 2
    resultados.clear()
    recorrer(argumentos.url.rstrip("/"), argumentos.host, argumentos.https, os.environ.get("CURSOSIA_DUENO"), os.environ.get("CURSOSIA_DUENO_CLAVE"))
    return 1 if FALLA in resultados else 0


if __name__ == "__main__":
    sys.exit(main())
