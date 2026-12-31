"""El recorrido de ensayo (comprobar_sitio.py) contra un servidor de verdad levantado por las pruebas, no contra el cliente de pruebas."""
import pytest

import comprobar_sitio as ensayo

pytestmark = pytest.mark.django_db(transaction=True)  # el servidor corre en otro hilo: necesita ver lo que la prueba guarda


@pytest.fixture
def sitio(live_server, curso_publicado):
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    return ensayo.Sitio(live_server.url)


def fallas():
    return [estado for estado in ensayo.resultados if estado == ensayo.FALLA]


def test_las_paginas_publicas_responden_y_se_encuentra_un_curso(sitio):
    _, curso = ensayo.comprobar_paginas_publicas(sitio)
    assert curso == "/cursos/python-desde-cero/" and not fallas()


def test_los_errores_son_amables_y_no_filtran_datos_de_depuracion(sitio):
    ensayo.comprobar_errores(sitio)
    assert not fallas()
    assert ensayo.AVISO not in ensayo.resultados  # el 404 es propio y ofrece un camino de vuelta


def test_lo_privado_sigue_privado(sitio):
    ensayo.comprobar_privado(sitio, "/cursos/python-desde-cero/")
    assert not fallas()


def test_las_cabeceras_y_las_cookies_son_las_esperadas(sitio):
    ensayo.comprobar_cabeceras(sitio)
    assert not fallas()


def test_el_recorrido_comprueba_la_politica_de_contenido(sitio):
    ensayo.comprobar_cabeceras(sitio)
    assert any(estado == ensayo.OK and "content-security-policy: script-src 'self'" in texto for estado, texto in ensayo.mensajes)


def test_el_recorrido_comprueba_el_punto_de_salud(sitio):
    ensayo.comprobar_paginas_publicas(sitio)
    assert any(estado == ensayo.OK and "/salud/ → 200" in texto for estado, texto in ensayo.mensajes)


def test_un_punto_de_salud_que_falla_es_una_falla():
    vistas = ejecutar(ensayo.comprobar_paginas_publicas, **{"/salud/": Falsa(503, '{"estado": "falla"}')})
    assert any("/salud/ → 503" in texto for texto in vistas)


def test_un_punto_de_salud_que_responde_200_pero_no_dice_ok_es_una_falla():
    vistas = ejecutar(ensayo.comprobar_paginas_publicas, **{"/salud/": Falsa(200, "<html>otra cosa</html>")})
    assert any("/salud/ → 200" in texto for texto in vistas)


def test_robots_y_el_mapa_del_sitio_estan_bien(sitio):
    ensayo.comprobar_buscadores(sitio)
    assert not fallas()


def test_un_post_sin_token_se_rechaza_con_403(sitio):
    ensayo.comprobar_post(sitio)
    assert not fallas()


def test_sin_https_no_se_pide_secure_ni_hsts(sitio):
    ensayo.comprobar_cabeceras(sitio)
    textos = " ".join(texto for _, texto in ensayo.mensajes)
    assert "Secure" not in textos and "strict-transport-security" not in textos  # solo se revisa lo que corresponde a un sitio sin HTTPS


def test_con_https_se_pide_secure_y_hsts_y_se_avisa_si_faltan(live_server, curso_publicado):
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    ensayo.comprobar_cabeceras(ensayo.Sitio(live_server.url, https=True))
    # el servidor de pruebas no activa USAR_HTTPS: el recorrido lo AVISA (no es una falla: depende de cómo se publique)
    avisos = [texto for estado, texto in ensayo.mensajes if estado == ensayo.AVISO]
    assert any("strict-transport-security" in texto for texto in avisos)
    assert any("Secure" in texto for texto in avisos)
    assert not fallas()


def test_el_servidor_de_desarrollo_se_delata_con_su_version_y_el_recorrido_lo_avisa(sitio):
    ensayo.comprobar_cabeceras(sitio)
    assert any(estado == ensayo.AVISO and "versión" in texto for estado, texto in ensayo.mensajes)


def test_si_nginx_corta_la_conexion_ante_un_host_desconocido_eso_es_lo_correcto(sitio, monkeypatch):
    # el servidor de casa responde 444 (cierra sin responder) a un dominio que no esté dado de alta
    pedir = sitio.pedir

    def pedir_con_host_malo(ruta, *args, host=None, **kwargs):
        if host:
            raise ensayo.http.client.RemoteDisconnected("Remote end closed connection without response")
        return pedir(ruta, *args, **kwargs)

    monkeypatch.setattr(sitio, "pedir", pedir_con_host_malo)
    ensayo.comprobar_errores(sitio)
    assert not fallas()
    assert any("cierra la conexión" in texto for _, texto in ensayo.mensajes)


def test_un_problema_de_conexion_en_un_grupo_no_impide_revisar_los_demas(live_server, curso_publicado, monkeypatch, capsys):
    def se_cae(sitio):
        raise ConnectionResetError("se cayó")

    monkeypatch.setattr(ensayo, "comprobar_errores", se_cae)
    assert ensayo.main([live_server.url]) == 1
    salida = capsys.readouterr().out
    assert "no se pudo revisar las páginas de error: se cayó" in salida
    assert "== Buscadores" in salida  # siguió con el resto


def test_si_el_sitio_no_responde_el_recorrido_termina_con_codigo_1(capsys):
    assert ensayo.main(["http://127.0.0.1:1"]) == 1
    assert "no se pudo hablar con el sitio" in capsys.readouterr().out


def test_el_recorrido_completo_contra_el_servidor_de_pruebas_no_da_ninguna_falla(live_server, curso_publicado, capsys):
    codigo = ensayo.main([live_server.url, "--con-post"])
    salida = capsys.readouterr().out
    # el servidor de pruebas no sirve los estáticos publicados ni tiene nginx: eso se ensaya con gunicorn y nginx (docs/ENSAYO.md);
    # aquí se comprueba el resto. Si el CSS fuera lo único que falla, el código sería 1.
    fallas_reales = [linea for linea in salida.splitlines() if linea.startswith("FALLA") and "CSS" not in linea]
    assert fallas_reales == []
    assert codigo in (0, 1)


def test_sin_con_post_el_recorrido_no_hace_ningun_post_y_con_el_si(live_server, curso_publicado, capsys):
    ensayo.main([live_server.url])
    sin = capsys.readouterr().out
    ensayo.main([live_server.url, "--con-post"])
    con = capsys.readouterr().out
    assert "== Un POST sin token CSRF" not in sin
    assert "== Un POST sin token CSRF (--con-post)" in con


def test_una_falla_inventada_hace_que_el_recorrido_termine_con_codigo_1(live_server, curso_publicado, monkeypatch, capsys):
    monkeypatch.setattr(ensayo, "comprobar_buscadores", lambda sitio: ensayo.anotar(ensayo.FALLA, "falla inventada"))
    assert ensayo.main([live_server.url]) == 1
    assert "falla inventada" in capsys.readouterr().out


# ---------- ante un sitio DEFECTUOSO, el recorrido tiene que decir FALLA ----------

class Falsa:
    """Una respuesta inventada con la misma forma que la del script."""

    def __init__(self, estado=200, texto="", cabeceras=None, cookies=None):
        self.estado = estado
        self.cuerpo = texto.encode()
        self.cabeceras = {k.lower(): v for k, v in (cabeceras or {}).items()}
        self.cookies = cookies or []
        self.milisegundos = 1.0

    @property
    def texto(self):
        return self.cuerpo.decode()

    def cabecera(self, nombre):
        return self.cabeceras.get(nombre.lower(), "")


SEGURAS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin", "X-Robots-Tag": "noindex, nofollow", "Server": "nginx",
          "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-src https://www.youtube-nocookie.com"}
INICIO = '<html><meta name="description" content="x"><link rel="canonical" href="/"><link rel="stylesheet" href="/static/css/estilos.44db85a1d1ad.css">'


class SitioSano:
    """Un sitio que responde TODO como debe; cada prueba le cambia UNA respuesta para romperlo."""

    def __init__(self, cambios=None, **mas):
        self.cambios = {**(cambios or {}), **mas}  # las claves pueden ser una ruta o una tupla (método, ruta)
        self.https = False
        self.esquema = "http"

    def pedir(self, ruta, metodo="GET", cabeceras=None, cuerpo=None, host=None):
        if host:  # un Host no permitido
            return self.cambios.get("host", Falsa(400, "Bad Request", SEGURAS))
        if (metodo, ruta) in self.cambios:
            return self.cambios[(metodo, ruta)]
        if ruta in self.cambios:
            return self.cambios[ruta]
        sanas = {
            "/cursos/": Falsa(200, '<a href="/cursos/python/">curso</a>', SEGURAS),
            "/salud/": Falsa(200, '{"estado": "ok"}', SEGURAS),
            "/entrar/": Falsa(200, INICIO, {**SEGURAS}, ["csrftoken=abc; SameSite=Lax; Path=/"]),
            "/esta-pagina-no-existe-xyz/": Falsa(404, "<title>No encontramos</title><a href='/'>Ir al inicio</a>", SEGURAS),
            "/cuenta/": Falsa(302, "", {"Location": "/entrar/?next=/cuenta/"}),
            "/admin/": Falsa(302, "", {"Location": "/admin/login/?next=/admin/"}),
            "/cursos/python/leccion/1/": Falsa(302, "", {"Location": "/entrar/"}),
            "/cursos/python/leccion/1/guia/pdf/": Falsa(302, "", {"Location": "/entrar/"}),
            "/pedidos/1/": Falsa(302, "", {"Location": "/entrar/?next=/pedidos/1/"}),
            "/pedidos/1/comprobante/": Falsa(302, "", {"Location": "/entrar/?next=/pedidos/1/comprobante/"}),
            "/pedidos/1/qr/": Falsa(302, "", {"Location": "/entrar/?next=/pedidos/1/qr/"}),
            "/media/": Falsa(404), "/media/guias/": Falsa(404), "/media/sitio/": Falsa(404), "/media/comprobantes/": Falsa(404),
            "/robots.txt": Falsa(200, "User-agent: *\nDisallow: /admin/\nSitemap: http://x/sitemap.xml", {"Content-Type": "text/plain"}),
            "/sitemap.xml": Falsa(200, "<loc>http://x/</loc>"),
            "/logo/": Falsa(404),
            "/cursos/x/inscribirse/": Falsa(405),
            "/static/css/estilos.44db85a1d1ad.css": Falsa(200, "body{}", {"Content-Type": "text/css", "Cache-Control": "max-age=31536000", "Content-Encoding": "gzip", "ETag": "a"}),
        }
        if ruta == "/contacto/" and metodo == "POST":
            return Falsa(403, "", SEGURAS)
        return sanas.get(ruta, Falsa(200, INICIO, {"Content-Encoding": "gzip", **SEGURAS}))


def ejecutar(comprobacion, *args, cambios=None, **mas):
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    comprobacion(SitioSano(cambios, **mas), *args)
    return [texto for estado, texto in ensayo.mensajes if estado == ensayo.FALLA]


def test_un_sitio_sano_no_da_ninguna_falla_en_ningun_grupo():
    for comprobacion, args in ((ensayo.comprobar_errores, ()), (ensayo.comprobar_privado, ("/cursos/python/",)), (ensayo.comprobar_cabeceras, ()), (ensayo.comprobar_buscadores, ()), (ensayo.comprobar_logo, ())):
        assert ejecutar(comprobacion, *args) == [], comprobacion.__name__


@pytest.mark.parametrize(
    "ruta, respuesta, fragmento",
    [
        ("/cuenta/", Falsa(200, "mi cuenta"), "/cuenta/ sin sesión"),
        ("/admin/", Falsa(200, "panel"), "/admin/ sin sesión"),
        ("/cursos/python/leccion/1/", Falsa(200, "contenido de la lección"), "una lección sin sesión"),
        ("/cursos/python/leccion/1/guia/pdf/", Falsa(200, "%PDF"), "una guía sin sesión"),
        ("/media/", Falsa(200, "Index of /media/"), "/media/ → 200"),
        ("/media/guias/", Falsa(200, "guia.pdf"), "/media/guias/ → 200"),
        ("/media/sitio/", Falsa(403), "/media/sitio/ → 403"),
        ("/media/comprobantes/", Falsa(200, "comprobante.png"), "/media/comprobantes/ → 200"),
        ("/pedidos/1/", Falsa(200, "tu pedido"), "/pedidos/1/ sin sesión"),
        ("/pedidos/1/comprobante/", Falsa(200, "PNG"), "/pedidos/1/comprobante/ sin sesión"),
        ("/pedidos/1/qr/", Falsa(200, "PNG"), "/pedidos/1/qr/ sin sesión"),
        ("/admin/login/", Falsa(500), "/admin/login/ → 500"),
    ],
)
def test_lo_privado_que_se_abre_o_se_publica_es_una_falla(ruta, respuesta, fragmento):
    fallas_vistas = ejecutar(ensayo.comprobar_privado, "/cursos/python/", **{ruta: respuesta})
    assert any(fragmento in texto for texto in fallas_vistas), fallas_vistas


def test_un_404_que_muestra_datos_de_depuracion_es_una_falla():
    vistas = ejecutar(ensayo.comprobar_errores, **{"/esta-pagina-no-existe-xyz/": Falsa(404, "Using the URLconf defined in config.urls, Django tried these URL patterns")})
    assert any("depuración" in texto for texto in vistas)


def test_una_direccion_inexistente_que_responde_200_es_una_falla():
    assert ejecutar(ensayo.comprobar_errores, **{"/esta-pagina-no-existe-xyz/": Falsa(200, "hola")})


def test_un_host_no_permitido_que_responde_200_es_una_falla():
    assert any("Host no permitido" in texto for texto in ejecutar(ensayo.comprobar_errores, host=Falsa(200, "bienvenido")))


def test_una_accion_solo_post_que_responde_200_a_un_get_es_una_falla():
    assert any("solo acepta POST" in texto for texto in ejecutar(ensayo.comprobar_errores, **{"/cursos/x/inscribirse/": Falsa(200, "ok")}))


@pytest.mark.parametrize("cabecera", ["X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "X-Robots-Tag", "Content-Security-Policy"])
def test_una_cabecera_de_seguridad_que_falta_es_una_falla(cabecera):
    sin = {k: v for k, v in SEGURAS.items() if k != cabecera}
    assert any(cabecera.lower() in texto for texto in ejecutar(ensayo.comprobar_cabeceras, **{"/entrar/": Falsa(200, INICIO, sin, ["csrftoken=a; SameSite=Lax"])}))


@pytest.mark.parametrize("politica", ["default-src 'self'", "script-src 'self' 'unsafe-inline'", "script-src *", "script-src 'self' https://cdn.ejemplo.com"])
def test_una_politica_que_deja_scripts_en_linea_o_de_otros_sitios_es_una_falla(politica):
    mala = {**SEGURAS, "Content-Security-Policy": politica}
    assert any("content-security-policy" in texto for texto in ejecutar(ensayo.comprobar_cabeceras, **{"/entrar/": Falsa(200, INICIO, mala, ["csrftoken=a; SameSite=Lax"])}))


def test_x_frame_options_con_otro_valor_es_una_falla():
    mala = {**SEGURAS, "X-Frame-Options": "SAMEORIGIN"}
    assert any("x-frame-options" in texto for texto in ejecutar(ensayo.comprobar_cabeceras, **{"/entrar/": Falsa(200, INICIO, mala, ["csrftoken=a; SameSite=Lax"])}))


def test_robots_que_no_prohibe_el_panel_o_no_dice_donde_esta_el_mapa_es_una_falla():
    assert ejecutar(ensayo.comprobar_buscadores, **{"/robots.txt": Falsa(200, "User-agent: *\nDisallow: /cuenta/", {"Content-Type": "text/plain"})})


def test_un_mapa_del_sitio_con_lecciones_es_una_falla():
    assert any("lecciones" in texto for texto in ejecutar(ensayo.comprobar_buscadores, **{"/sitemap.xml": Falsa(200, "<loc>http://x/cursos/a/leccion/3/</loc>")}))


def test_un_sitio_que_no_responde_robots_ni_mapa_es_una_falla():
    vistas = ejecutar(ensayo.comprobar_buscadores, **{"/robots.txt": Falsa(500), "/sitemap.xml": Falsa(404)})
    assert len(vistas) >= 2


def test_un_post_sin_token_que_se_acepta_es_una_falla():
    vistas = ejecutar(ensayo.comprobar_post, cambios={("POST", "/contacto/"): Falsa(302, "", {"Location": "/contacto/"})})
    assert any("POST a /contacto/" in texto for texto in vistas)


def test_un_post_rechazado_que_filtra_un_traceback_es_una_falla():
    assert any("depuración" in texto for texto in ejecutar(ensayo.comprobar_post, cambios={("POST", "/contacto/"): Falsa(403, "Traceback (most recent call last)")}))


def test_una_pagina_publica_que_da_500_es_una_falla():
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    ensayo.comprobar_paginas_publicas(SitioSano(**{"/preguntas/": Falsa(500)}))
    assert any(estado == ensayo.FALLA and "/preguntas/" in texto for estado, texto in ensayo.mensajes)


def test_un_css_que_no_responde_o_con_tipo_equivocado_es_una_falla():
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    ensayo.comprobar_estaticos(SitioSano(**{"/static/css/estilos.44db85a1d1ad.css": Falsa(404)}), Falsa(200, INICIO))
    assert any(estado == ensayo.FALLA for estado, _ in ensayo.mensajes)
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    ensayo.comprobar_estaticos(SitioSano(**{"/static/css/estilos.44db85a1d1ad.css": Falsa(200, "x", {"Content-Type": "text/html"})}), Falsa(200, INICIO))
    assert any(estado == ensayo.FALLA and "tipo del CSS" in texto for estado, texto in ensayo.mensajes)


def test_un_css_sin_comprimir_sin_huella_o_con_poca_cache_son_avisos_y_no_fallas():
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    sin_nada = Falsa(200, "x", {"Content-Type": "text/css"})
    ensayo.comprobar_estaticos(SitioSano(**{"/static/css/estilos.css": sin_nada}), Falsa(200, '<link href="/static/css/estilos.css">'))
    avisos = [texto for estado, texto in ensayo.mensajes if estado == ensayo.AVISO]
    assert any("huella" in t for t in avisos) and any("caché" in t for t in avisos) and any("comprimido" in t for t in avisos)
    assert not fallas()


def test_si_la_pagina_de_inicio_no_enlaza_ningun_css_es_una_falla():
    ensayo.resultados.clear()
    ensayo.mensajes.clear()
    ensayo.comprobar_estaticos(SitioSano(), Falsa(200, "<html>sin estilos</html>"))
    assert any(estado == ensayo.FALLA for estado, _ in ensayo.mensajes)


def test_el_resumen_cuenta_bien_y_el_codigo_de_salida_es_1_con_una_sola_falla(monkeypatch, capsys):
    monkeypatch.setattr(ensayo, "Sitio", lambda *a, **k: SitioSano(**{"/media/": Falsa(200)}))
    assert ensayo.main(["http://x"]) == 1
    assert "1 fallas" in capsys.readouterr().out


def test_con_todo_en_orden_el_codigo_de_salida_es_0(monkeypatch, capsys):
    monkeypatch.setattr(ensayo, "Sitio", lambda *a, **k: SitioSano())
    assert ensayo.main(["http://x"]) == 0
    assert "0 fallas" in capsys.readouterr().out


# ---------- lo que el script manda por la red ----------

class ConexionQueAnota:
    """Una conexión que no sale a ninguna red: guarda las cabeceras que se le piden enviar."""

    enviadas = []

    def __init__(self, servidor, puerto, timeout=None):
        self.servidor, self.puerto = servidor, puerto

    def request(self, metodo, ruta, body=None, headers=None):
        ConexionQueAnota.enviadas.append({"metodo": metodo, "ruta": ruta, "cabeceras": headers, "servidor": self.servidor, "puerto": self.puerto})

    def getresponse(self):
        class Respuesta:
            status = 200

            def getheaders(self):
                return [("Content-Type", "text/html")]

            def read(self):
                return b"ok"

        return Respuesta()

    def close(self):
        pass


@pytest.fixture
def red(monkeypatch):
    ConexionQueAnota.enviadas = []
    monkeypatch.setattr(ensayo.http.client, "HTTPConnection", ConexionQueAnota)
    monkeypatch.setattr(ensayo.http.client, "HTTPSConnection", ConexionQueAnota)
    return ConexionQueAnota.enviadas


def test_con_https_manda_x_forwarded_proto_como_lo_hace_cloudflare(red):
    ensayo.Sitio("http://127.0.0.1", https=True).pedir("/")
    assert red[0]["cabeceras"]["X-Forwarded-Proto"] == "https"


def test_sin_https_no_manda_x_forwarded_proto(red):
    ensayo.Sitio("http://127.0.0.1").pedir("/")
    assert "X-Forwarded-Proto" not in red[0]["cabeceras"]


def test_con_host_manda_ese_nombre_de_dominio_y_se_conecta_a_la_direccion_dada(red):
    ensayo.Sitio("http://127.0.0.1:8080", host="lms.yase.my").pedir("/cursos/")
    assert red[0]["cabeceras"]["Host"] == "lms.yase.my"
    assert (red[0]["servidor"], red[0]["puerto"], red[0]["ruta"]) == ("127.0.0.1", 8080, "/cursos/")


def test_sin_host_manda_el_de_la_direccion(red):
    ensayo.Sitio("http://127.0.0.1:8080").pedir("/")
    assert red[0]["cabeceras"]["Host"] == "127.0.0.1:8080"


def test_un_host_distinto_por_pedido_pisa_el_del_sitio(red):
    ensayo.Sitio("http://127.0.0.1", host="lms.yase.my").pedir("/", host="otro.example")
    assert red[0]["cabeceras"]["Host"] == "otro.example"


def test_por_defecto_solo_hace_pedidos_get(red):
    sitio = ensayo.Sitio("http://127.0.0.1")
    for comprobacion in (ensayo.comprobar_paginas_publicas, ensayo.comprobar_errores, ensayo.comprobar_cabeceras, ensayo.comprobar_buscadores, ensayo.comprobar_logo):
        comprobacion(sitio)
    assert len(red) > 10
    assert {pedido["metodo"] for pedido in red} == {"GET"}  # no escribe nada en el sitio


def test_el_post_solo_se_hace_si_se_pide_con_con_post(monkeypatch, red):
    sitio = ensayo.Sitio("http://127.0.0.1")
    ensayo.comprobar_post(sitio)
    assert [pedido["metodo"] for pedido in red] == ["POST"]
