#!/usr/bin/env python3
"""Recorrido de ensayo: comprueba desde AFUERA que un Cursosia publicado funciona como debe (docs/ENSAYO.md).

Solo usa la biblioteca estándar de Python, así que corre en cualquier computadora (también en el servidor, sin instalar nada).
Por defecto solo hace pedidos GET: no escribe ni cambia nada en el sitio.

Uso:
    python comprobar_sitio.py http://127.0.0.1:8000
    python comprobar_sitio.py http://127.0.0.1 --host lms.yase.my --https      # por dentro del servidor, como llega desde Cloudflare
    python comprobar_sitio.py https://lms.ejemplo.com --con-post                # además, un POST sin token (debe dar 403)

Cada línea dice OK, AVISO (conviene mirarlo) o FALLA (hay que arreglarlo). Si hay alguna FALLA, termina con código 1.
"""
import argparse
import http.client
import re
import sys
import time
import urllib.parse

OK, AVISO, FALLA = "OK    ", "AVISO ", "FALLA "
resultados = []
mensajes = []  # (estado, texto) de cada comprobación: para las pruebas del propio script


def anotar(estado, mensaje):
    resultados.append(estado)
    mensajes.append((estado, mensaje))
    print(f"{estado} {mensaje}")


class Sitio:
    """Pedidos HTTP sin seguir redirecciones (se quiere VER el 302) y con las cabeceras que pidas."""

    def __init__(self, base, host=None, https=False):
        partes = urllib.parse.urlsplit(base)
        self.esquema = partes.scheme
        self.servidor = partes.hostname
        self.puerto = partes.port or (443 if partes.scheme == "https" else 80)
        self.host = host or partes.netloc
        self.https = https  # manda X-Forwarded-Proto: https, como lo hace Cloudflare delante del servidor

    def pedir(self, ruta, metodo="GET", cabeceras=None, cuerpo=None, host=None):
        clase = http.client.HTTPSConnection if self.esquema == "https" else http.client.HTTPConnection
        conexion = clase(self.servidor, self.puerto, timeout=20)
        enviadas = {"Host": host or self.host, "Accept-Encoding": "identity", "User-Agent": "comprobar_sitio/1"}
        if self.https:
            enviadas["X-Forwarded-Proto"] = "https"
        enviadas.update(cabeceras or {})
        inicio = time.perf_counter()
        conexion.request(metodo, ruta, body=cuerpo, headers=enviadas)
        respuesta = conexion.getresponse()
        datos = respuesta.read()
        milisegundos = (time.perf_counter() - inicio) * 1000
        conexion.close()
        return Respuesta(respuesta, datos, milisegundos)


class Respuesta:
    def __init__(self, respuesta, datos, milisegundos):
        self.estado = respuesta.status
        self.cabeceras = {k.lower(): v for k, v in respuesta.getheaders()}
        self.cookies = [v for k, v in respuesta.getheaders() if k.lower() == "set-cookie"]
        self.cuerpo = datos
        self.milisegundos = milisegundos

    @property
    def texto(self):
        return self.cuerpo.decode("utf-8", errors="replace")

    def cabecera(self, nombre):
        return self.cabeceras.get(nombre.lower(), "")


def comprobar_paginas_publicas(sitio):
    print("\n== Páginas públicas")
    for ruta in ("/", "/cursos/", "/preguntas/", "/contacto/", "/entrar/", "/registro/"):
        r = sitio.pedir(ruta)
        anotar(OK if r.estado == 200 else FALLA, f"{ruta} → {r.estado} ({r.milisegundos:.0f} ms)")
    r = sitio.pedir("/salud/")
    anotar(OK if r.estado == 200 and '"ok"' in r.texto else FALLA, f"/salud/ → {r.estado} (el punto de salud que consulta un monitor externo)")
    inicio = sitio.pedir("/")
    curso = re.search(r'href="(/cursos/[a-z0-9-]+/)"', sitio.pedir("/cursos/").texto)
    if curso:
        r = sitio.pedir(curso.group(1))
        anotar(OK if r.estado == 200 else FALLA, f"{curso.group(1)} → {r.estado}")
    else:
        anotar(AVISO, "no hay ningún curso publicado en el catálogo: no se pudo revisar la página de un curso")
    return inicio, (curso.group(1) if curso else None)


def comprobar_estaticos(sitio, inicio):
    print("\n== Archivos estáticos (CSS)")
    enlace = re.search(r'href="(/static/css/[^"]+)"', inicio.texto)
    if not enlace:
        anotar(FALLA, "la página de inicio no enlaza ningún CSS en /static/css/")
        return
    ruta = enlace.group(1)
    anotar(OK if re.search(r"\.[0-9a-f]{12}\.css$", ruta) else AVISO, f"el CSS lleva huella en el nombre ({ruta.rsplit('/', 1)[-1]})")
    r = sitio.pedir(ruta, cabeceras={"Accept-Encoding": "gzip"})
    anotar(OK if r.estado == 200 else FALLA, f"el CSS responde {r.estado}")
    anotar(OK if r.cabecera("content-type").startswith("text/css") else FALLA, f"tipo del CSS: {r.cabecera('content-type') or '(ninguno)'}")
    cache = r.cabecera("cache-control")
    segundos = re.search(r"max-age=(\d+)", cache)
    anotar(OK if segundos and int(segundos.group(1)) >= 604800 else AVISO, f"caché del CSS: {cache or '(ninguna)'}")
    anotar(OK if r.cabecera("content-encoding") == "gzip" else AVISO, f"el CSS viaja comprimido (gzip): {r.cabecera('content-encoding') or 'no'}")
    condicional = sitio.pedir(ruta, cabeceras={"If-None-Match": r.cabecera("etag")}) if r.cabecera("etag") else None
    if condicional is not None:
        anotar(OK if condicional.estado == 304 else AVISO, f"pedido condicional del CSS → {condicional.estado} (se espera 304)")
    h = sitio.pedir("/", cabeceras={"Accept-Encoding": "gzip"})
    anotar(OK if h.cabecera("content-encoding") == "gzip" else AVISO, f"el HTML viaja comprimido (gzip): {h.cabecera('content-encoding') or 'no'}")


def comprobar_errores(sitio):
    print("\n== Páginas de error y DEBUG apagado")
    r = sitio.pedir("/esta-pagina-no-existe-xyz/")
    anotar(OK if r.estado == 404 else FALLA, f"una dirección que no existe → {r.estado}")
    filtra = [pista for pista in ("Using the URLconf", "DEBUG = True", "Traceback", "settings.py") if pista in r.texto]
    anotar(OK if not filtra else FALLA, "el 404 no filtra datos de depuración" if not filtra else f"el 404 muestra datos de depuración: {filtra}")
    propia = "<title>Not Found</title>" not in r.texto and "The requested resource was not found" not in r.texto
    anotar(OK if propia else AVISO, "el 404 es una página propia del sitio" if propia else "el 404 es el texto pelado de Django (sin diseño ni enlace al inicio)")
    anotar(OK if "menu-abrir" in r.texto or "Volver" in r.texto or "inicio" in r.texto.lower() else AVISO, "el 404 ofrece un camino de vuelta (menú o enlace al inicio)")
    try:
        malo = sitio.pedir("/", host="host-que-no-esta-permitido.example")
    except (http.client.RemoteDisconnected, ConnectionResetError):
        # el servidor de casa corta la conexión sin responder (nginx «return 444») a cualquier dominio que no esté dado de alta: es lo correcto
        anotar(OK, "un Host no permitido → nginx cierra la conexión sin responder (444)")
    else:
        anotar(OK if malo.estado == 400 else FALLA, f"un Host no permitido → {malo.estado} (se espera 400, o que nginx corte la conexión)")
        anotar(OK if "host-que-no-esta-permitido" not in malo.texto else AVISO, "el error de Host no repite lo recibido en la página")
    inscribir = sitio.pedir("/cursos/x/inscribirse/")
    anotar(OK if inscribir.estado in (404, 405) else FALLA, f"GET a una acción que solo acepta POST → {inscribir.estado}")


def comprobar_privado(sitio, curso):
    print("\n== Lo privado sigue privado")
    for ruta, esperado in (("/cuenta/", "/entrar/"), ("/admin/", "/admin/login/")):
        r = sitio.pedir(ruta)
        destino = urllib.parse.urlsplit(r.cabecera("location")).path
        anotar(OK if r.estado == 302 and destino == esperado else FALLA, f"{ruta} sin sesión → {r.estado} hacia {destino or '(nada)'}")
    if curso:
        r = sitio.pedir(f"{curso}leccion/1/")
        anotar(OK if r.estado in (302, 404) else FALLA, f"una lección sin sesión → {r.estado} (no debe mostrar su contenido)")
        r = sitio.pedir(f"{curso}leccion/1/guia/pdf/")
        anotar(OK if r.estado in (302, 404) else FALLA, f"una guía sin sesión → {r.estado} (no debe descargarse)")
    for ruta in ("/pedidos/1/", "/pedidos/1/comprobante/", "/pedidos/1/qr/"):  # la compra, el comprobante y el QR: solo con sesión
        r = sitio.pedir(ruta)
        destino = urllib.parse.urlsplit(r.cabecera("location")).path
        anotar(OK if r.estado == 302 and destino == "/entrar/" else FALLA, f"{ruta} sin sesión → {r.estado} hacia {destino or '(nada)'}")
    for ruta in ("/media/", "/media/guias/", "/media/sitio/", "/media/comprobantes/"):
        r = sitio.pedir(ruta)
        anotar(OK if r.estado == 404 else FALLA, f"{ruta} → {r.estado} (la carpeta de archivos subidos no se publica)")
    r = sitio.pedir("/admin/login/")
    anotar(OK if r.estado == 200 else FALLA, f"/admin/login/ → {r.estado}")


def comprobar_cabeceras(sitio):
    print("\n== Cabeceras y cookies")
    r = sitio.pedir("/entrar/")
    for nombre, valor in (("x-content-type-options", "nosniff"), ("x-frame-options", "DENY"), ("referrer-policy", "")):
        actual = r.cabecera(nombre)
        anotar(OK if actual and (not valor or actual.upper() == valor.upper()) else FALLA, f"{nombre}: {actual or '(falta)'}")
    anotar(OK if "noindex" in r.cabecera("x-robots-tag") else FALLA, f"x-robots-tag en /entrar/: {r.cabecera('x-robots-tag') or '(falta)'}")
    csp = r.cabecera("content-security-policy")
    scripts = next((d.split()[1:] for d in csp.split(";") if d.split()[:1] == ["script-src"]), None)
    anotar(OK if scripts == ["'self'"] else FALLA, f"content-security-policy: script-src {' '.join(scripts) if scripts is not None else '(falta la política)'} (solo scripts de este sitio, ninguno en línea)")
    if sitio.https:
        hsts = r.cabecera("strict-transport-security")
        anotar(OK if hsts else AVISO, f"strict-transport-security: {hsts or '(falta: USAR_HTTPS debería estar activo)'}")
    csrf = [c for c in r.cookies if c.lower().startswith("csrftoken=")]
    if csrf:
        cookie = csrf[0].lower()
        anotar(OK if "samesite=lax" in cookie else AVISO, "la cookie csrftoken lleva SameSite=Lax")
        if sitio.https:
            anotar(OK if "secure" in cookie else AVISO, "la cookie csrftoken lleva Secure (se pidió como si fuera HTTPS)")
    else:
        anotar(AVISO, "/entrar/ no puso la cookie csrftoken")
    servidor = r.cabecera("server")
    anotar(OK if not re.search(r"\d+\.\d+", servidor) else AVISO, f"la cabecera Server no dice la versión: {servidor or '(ninguna)'}")


def comprobar_buscadores(sitio):
    print("\n== Buscadores")
    r = sitio.pedir("/robots.txt")
    anotar(OK if r.estado == 200 and "text/plain" in r.cabecera("content-type") else FALLA, f"/robots.txt → {r.estado}")
    anotar(OK if "Disallow: /admin/" in r.texto and "Sitemap:" in r.texto else FALLA, "robots.txt prohíbe /admin/ y dice dónde está el mapa")
    esquema = "https" if sitio.https else sitio.esquema
    anotar(OK if re.search(rf"Sitemap: {esquema}://", r.texto) else AVISO, f"la línea Sitemap usa {esquema}://")
    m = sitio.pedir("/sitemap.xml")
    anotar(OK if m.estado == 200 else FALLA, f"/sitemap.xml → {m.estado}")
    anotar(OK if "/leccion/" not in m.texto else FALLA, "el mapa del sitio no incluye lecciones")
    inicio = sitio.pedir("/")
    descripcion = re.search(r'<meta name="description" content="([^"]*)"', inicio.texto)
    anotar(OK if descripcion and descripcion.group(1) else AVISO, "el inicio tiene meta description")
    anotar(OK if 'rel="canonical"' in inicio.texto else AVISO, "el inicio tiene dirección canónica")


def comprobar_logo(sitio):
    print("\n== Logo")
    r = sitio.pedir("/logo/")
    if r.estado == 404:
        anotar(OK, "no hay logo propio (/logo/ → 404, lo normal si no se subió ninguno)")
    else:
        anotar(OK if r.estado == 200 and len(r.cuerpo) < 100_000 else AVISO, f"/logo/ → {r.estado}, {len(r.cuerpo) / 1024:.0f} KB (debería ser liviano)")


def comprobar_post(sitio):
    print("\n== Un POST sin token CSRF (--con-post)")
    r = sitio.pedir("/contacto/", metodo="POST", cabeceras={"Content-Type": "application/x-www-form-urlencoded"}, cuerpo=b"nombre=x&correo=x%40x.com&mensaje=prueba")
    anotar(OK if r.estado == 403 else FALLA, f"POST a /contacto/ sin token → {r.estado} (se espera 403)")
    anotar(OK if "Traceback" not in r.texto else FALLA, "el 403 no filtra datos de depuración")


def main(argumentos=None):
    analizador = argparse.ArgumentParser(description="Recorrido de ensayo de un Cursosia publicado (solo GET por defecto).")
    analizador.add_argument("url", help="la dirección base, por ejemplo http://127.0.0.1:8000")
    analizador.add_argument("--host", help="el nombre de dominio que se manda en la cabecera Host (para probar por dentro del servidor)")
    analizador.add_argument("--https", action="store_true", help="manda X-Forwarded-Proto: https, como lo hace Cloudflare delante del servidor")
    analizador.add_argument("--con-post", action="store_true", help="además hace un POST SIN token (debe rechazarse con 403; no cambia nada)")
    opciones = analizador.parse_args(argumentos)

    resultados.clear()
    mensajes.clear()  # por si se llama más de una vez desde el mismo programa (las pruebas)
    sitio = Sitio(opciones.url, opciones.host, opciones.https)
    print(f"Comprobando {opciones.url}" + (f" (Host: {opciones.host})" if opciones.host else "") + (" como si llegara por HTTPS" if opciones.https else ""))
    try:
        inicio, curso = comprobar_paginas_publicas(sitio)
    except (OSError, http.client.HTTPException) as error:
        print(f"\n{FALLA} no se pudo hablar con el sitio: {error}")
        return 1
    grupos = [
        ("los archivos estáticos", lambda: comprobar_estaticos(sitio, inicio)),
        ("las páginas de error", lambda: comprobar_errores(sitio)),
        ("lo privado", lambda: comprobar_privado(sitio, curso)),
        ("las cabeceras", lambda: comprobar_cabeceras(sitio)),
        ("los buscadores", lambda: comprobar_buscadores(sitio)),
        ("el logo", lambda: comprobar_logo(sitio)),
    ]
    if opciones.con_post:
        grupos.append(("el POST sin token", lambda: comprobar_post(sitio)))
    for nombre, comprobacion in grupos:  # un problema en un grupo no impide revisar los demás
        try:
            comprobacion()
        except (OSError, http.client.HTTPException) as error:
            anotar(FALLA, f"no se pudo revisar {nombre}: {error}")
    print(f"\nResumen: {resultados.count(OK)} bien, {resultados.count(AVISO)} avisos, {resultados.count(FALLA)} fallas")
    return 1 if FALLA in resultados else 0


if __name__ == "__main__":
    sys.exit(main())
