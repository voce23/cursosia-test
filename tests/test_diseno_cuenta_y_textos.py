"""Cuenta, pedido, contacto, preguntas, textos y errores con su diseño nuevo (etapa 61).

Lo que depende de los píxeles se revisó en Chrome real (docs/DISENO.md); aquí se vigila la estructura y que nada de lo que el dueño edita quede fijo.
"""
import re
from pathlib import Path

import pytest
from django.conf import settings as ajustes_django

from cursos.models import Curso, Inscripcion
from cursos.pagos import crear_pedido
from paginas.models import AjustesSitio, Pagina, PreguntaFrecuente

pytestmark = pytest.mark.django_db

AUTH = ["/entrar/", "/registro/", "/recuperar/", "/recuperar/enviado/", "/recuperar/listo/", "/recuperar/MQ/token-invalido/"]


@pytest.fixture
def html_de(client):
    return lambda ruta: client.get(ruta).content.decode()


@pytest.fixture
def css():
    return (Path(ajustes_django.BASE_DIR) / "static" / "css" / "estilos.css").read_text(encoding="utf-8")


def regla(css, selector):
    return " ".join(re.findall(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", css))


# ---------- entrar, crear cuenta y recuperar: el panel de marca y la tarjeta ----------


@pytest.mark.parametrize("ruta", AUTH)
def test_las_paginas_de_cuenta_llevan_el_panel_de_marca_y_la_tarjeta_y_un_solo_titulo(html_de, ruta):
    html = html_de(ruta)
    assert 'class="auth-layout"' in html and 'class="auth-panel"' in html and 'class="auth-tarjeta"' in html
    assert len(re.findall(r"<h1[\s>]", html)) == 1
    assert html.index('class="auth-panel"') < html.index('class="auth-tarjeta"') < html.index("<h1")


def test_el_panel_de_marca_muestra_el_nombre_y_el_lema_que_el_dueno_escribio(html_de):
    ajustes = AjustesSitio.cargar()
    ajustes.nombre_sitio, ajustes.lema = "Academia Andina", "Aprende a tu ritmo"
    ajustes.save()
    panel = html_de("/entrar/").split('class="auth-panel"')[1].split("</div>")[0]
    assert '<p class="auth-nombre">Academia Andina</p>' in panel and '<p class="auth-lema">Aprende a tu ritmo</p>' in panel


def test_el_panel_de_marca_es_decorativo_y_no_repite_el_nombre_a_los_lectores_de_pantalla(html_de):
    assert '<div class="auth-panel" aria-hidden="true">' in html_de("/entrar/")  # el nombre ya está en la cabecera


def test_el_formulario_de_entrar_y_de_crear_cuenta_siguen_completos(html_de):
    entrar, registro = html_de("/entrar/"), html_de("/registro/")
    assert 'name="username"' in entrar and 'name="password"' in entrar and 'type="submit" class="boton">Entrar</button>' in entrar
    assert 'name="acepto"' in registro and 'class="campo campo-casilla"' in registro and "Crear mi cuenta" in registro


def test_la_ayuda_de_la_contrasena_no_va_dentro_de_un_parrafo(html_de):
    """Una lista dentro de un <p> es HTML inválido: el navegador cierra el párrafo y la lista sale con otro estilo."""
    registro = html_de("/registro/")
    assert '<div class="ayuda">' in registro and '<p class="ayuda"><ul' not in registro


def test_el_panel_de_marca_solo_se_ve_en_pantallas_anchas(css):
    assert "display: none" in regla(css, ".auth-panel")  # en el celular lo primero es el formulario
    ancho = css.split("@media (min-width: 56rem)")[1]
    assert "display: flex" in ancho.split(".auth-panel {")[1].split("}")[0]


# ---------- mi cuenta ----------


def test_mi_cuenta_muestra_cada_curso_con_su_portada_y_su_avance(alumno_en_sesion, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    html = alumno_en_sesion.get("/cuenta/").content.decode()
    tarjeta = html.split('class="tarjeta-curso mi-curso"')[1].split("</article>")[0]
    assert "portada-vacia" in tarjeta and "<span>PD</span>" in tarjeta  # sin imagen: las iniciales
    assert f'<a href="{curso_publicado.get_absolute_url()}">Python desde cero</a>' in tarjeta
    assert "0 de 4 lecciones · 0 %" in tarjeta and '<progress max="4" value="0">' in tarjeta


def test_mi_cuenta_usa_la_portada_del_curso_si_la_tiene(alumno_en_sesion, alumno, curso_publicado):
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    Curso.objects.filter(pk=curso_publicado.pk).update(imagen="portadas/curso-ab12.png")
    assert '/cursos/python-desde-cero/portada/?v=curso-ab12"' in alumno_en_sesion.get("/cuenta/").content.decode()


def test_mi_cuenta_sin_cursos_lo_dice_y_lleva_al_catalogo(alumno_en_sesion):
    html = alumno_en_sesion.get("/cuenta/").content.decode()
    assert "Todavía no estás inscrito en ningún curso." in html and 'href="/cursos/"' in html and "tarjeta-curso" not in html


def test_mi_cuenta_lista_los_pedidos_con_su_estado(alumno_en_sesion, alumno):
    curso = Curso.objects.create(titulo="Curso de pago", slug="de-pago", resumen="r", precio="49.00", publicado=True)
    pedido, _ = crear_pedido(alumno, curso)
    html = alumno_en_sesion.get("/cuenta/").content.decode()
    assert "<h2" in html and "Mis pedidos" in html
    assert f'<a href="{pedido.get_absolute_url()}">{pedido.referencia} · Curso de pago</a>' in html and "estado-pendiente" in html


def test_mi_cuenta_sin_pedidos_no_muestra_esa_seccion(alumno_en_sesion):
    assert "Mis pedidos" not in alumno_en_sesion.get("/cuenta/").content.decode()


# ---------- el pedido ----------


def test_el_pedido_pone_sus_tres_bloques_en_un_contenedor_y_en_el_mismo_orden(alumno_en_sesion, alumno):
    curso = Curso.objects.create(titulo="Curso de pago", slug="de-pago", resumen="r", precio="49.00", publicado=True)
    pedido, _ = crear_pedido(alumno, curso)
    html = alumno_en_sesion.get(pedido.get_absolute_url()).content.decode()
    assert html.count('class="pedido-layout"') == 1
    orden = [html.index(f'class="{clase}"') for clase in ("pedido-resumen", "pedido-pago", "pedido-subida")]
    assert orden == sorted(orden)  # estado, cómo pagar, comprobante: el orden de lectura no cambia aunque el CSS los acomode en dos columnas
    assert html.index('class="pedido-layout"') < orden[0] and html.index("</section>", orden[2]) < html.index("</main>")


def test_el_pedido_en_pantallas_anchas_pone_como_pagar_en_la_segunda_columna(css):
    ancho = css.split("@media (min-width: 64rem)")[-1]
    assert "grid-column: 2" in ancho.split(".pedido-pago {")[1].split("}")[0]


# ---------- contacto ----------


def test_contacto_muestra_los_datos_que_el_dueno_cargo_y_solo_esos(html_de):
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto, ajustes.whatsapp, ajustes.facebook = "hola@ejemplo.com", "59170000000", "https://facebook.com/ejemplo"
    ajustes.save()
    datos = html_de("/contacto/").split('class="contacto-datos"')[1].split("</aside>")[0]
    assert 'href="mailto:hola@ejemplo.com"' in datos and 'href="https://wa.me/59170000000"' in datos and 'href="https://facebook.com/ejemplo"' in datos
    assert "Instagram" not in datos and "YouTube" not in datos
    assert 'rel="noopener noreferrer"' in datos


def test_contacto_sin_datos_de_contacto_no_dibuja_la_columna_y_sigue_teniendo_su_formulario(html_de):
    html = html_de("/contacto/")
    assert "contacto-datos" not in html and 'name="mensaje"' in html and "Enviar mensaje" in html


def test_contacto_no_ejecuta_html_de_los_datos_del_dueno(html_de):
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto = "a@b.co"
    ajustes.whatsapp = "<b>x</b>"  # el campo admite 16 caracteres
    ajustes.save()
    datos = html_de("/contacto/").split('class="contacto-datos"')[1].split("</aside>")[0]
    assert "<b>x</b>" not in datos and "&lt;b&gt;x&lt;/b&gt;" in datos


# ---------- textos, preguntas y errores ----------


def publicar_pagina(slug, titulo, en_pie=True, **datos):
    # «terminos», «privacidad»… ya existen como borrador (la migración de los textos legales las siembra en toda base): se actualizan, no se crean
    pagina, _ = Pagina.objects.update_or_create(
        slug=slug, defaults={"titulo": titulo, "contenido": datos.pop("contenido", "Primer párrafo.\n\nSegundo párrafo."), "publicada": True, "en_pie": en_pie, **datos}
    )
    return pagina


def test_una_pagina_de_texto_lista_las_paginas_del_pie_y_marca_la_actual(html_de):
    publicar_pagina("terminos", "Términos y condiciones")
    publicar_pagina("privacidad", "Política de privacidad")
    publicar_pagina("interna", "Página interna", en_pie=False)
    html = html_de("/p/terminos/")
    otras = html.split('class="texto-otras"')[1].split("</aside>")[0]
    assert "Política de privacidad" in otras and "Página interna" not in otras  # solo las que el dueño muestra en el pie
    assert '<li class="actual"><a href="/p/terminos/" aria-current="true">Términos y condiciones</a></li>' in otras
    assert otras.count('aria-current="true"') == 1
    assert "<p>Primer párrafo.</p>" in html.split('class="texto-documento"')[1]


def test_una_pagina_de_texto_sin_paginas_en_el_pie_no_dibuja_la_lista(html_de):
    Pagina.objects.filter(en_pie=True).update(en_pie=False)  # las páginas legales sembradas por la migración no se muestran en el pie
    publicar_pagina("interna", "Página interna", en_pie=False)
    html = html_de("/p/interna/")
    assert "texto-otras" not in html and 'class="texto-layout texto-solo"' in html


def test_el_borrador_sigue_avisando_y_solo_lo_ve_el_dueno(client, admin_client):
    Pagina.objects.create(slug="borrador", titulo="Borrador", contenido="x", publicada=False)
    assert client.get("/p/borrador/").status_code == 404
    assert "Borrador: el público todavía no ve esta página." in admin_client.get("/p/borrador/").content.decode()


def test_las_preguntas_frecuentes_son_plegables_y_sin_preguntas_lo_dicen(html_de):
    assert "Todavía no hay preguntas frecuentes." in html_de("/preguntas/")
    PreguntaFrecuente.objects.create(pregunta="¿Cómo pago?", respuesta="Con el QR.\n\nO transferencia.", visible=True)
    PreguntaFrecuente.objects.create(pregunta="Oculta", respuesta="x", visible=False)
    html = html_de("/preguntas/")
    assert html.count('<details class="pregunta">') == 1 and "<summary>¿Cómo pago?</summary>" in html and "<p>Con el QR.</p>" in html and "Oculta" not in html


@pytest.mark.parametrize("ruta,codigo", [("/no-existe-de-verdad/", "404")])
def test_la_pagina_de_error_muestra_su_codigo_y_sus_botones(html_de, ruta, codigo):
    html = html_de(ruta)
    assert f'<p class="error-codigo" aria-hidden="true">{codigo}</p>' in html and 'class="pagina-error"' in html
    assert len(re.findall(r"<h1[\s>]", html)) == 1 and '<a class="boton" href="/">Ir al inicio</a>' in html


def test_la_pagina_500_sigue_siendo_autonoma_y_dice_su_codigo():
    contenido = (Path(ajustes_django.BASE_DIR) / "templates" / "500.html").read_text(encoding="utf-8")
    codigo = re.sub(r"\{% comment %\}.*?\{% endcomment %\}", "", contenido, flags=re.S)  # el comentario de arriba explica por qué no usa estas etiquetas
    assert "{% extends" not in codigo and "{% static" not in codigo and "{% url" not in codigo and "{%" not in codigo  # no depende de nada que pueda estar caído
    assert '<p class="codigo" aria-hidden="true">500</p>' in contenido and "<h1>Algo falló de nuestro lado</h1>" in contenido


# ---------- ninguna página sigue marcada como «angosta» ----------


def test_ninguna_plantilla_ni_el_css_usan_ya_la_salida_temporal_angosta(css):
    raiz = Path(ajustes_django.BASE_DIR)
    con_marca = [str(p.relative_to(raiz)) for p in raiz.rglob("*.html") if ".venv" not in p.parts and "contenido--angosto" in p.read_text(encoding="utf-8")]
    assert not con_marca, con_marca
    assert "contenido--angosto" not in css


@pytest.mark.parametrize("ruta", ["/", "/cursos/", "/contacto/", "/preguntas/", "/entrar/", "/registro/", "/recuperar/"])
def test_todas_las_paginas_publicas_miden_lo_mismo_que_la_cabecera(html_de, ruta):
    html = html_de(ruta)
    assert '<div class="contenido">' in html  # sin ninguna clase extra que la angoste


def test_el_pie_queda_abajo_aunque_la_pagina_sea_corta(css):
    assert "flex-direction: column" in regla(css, "body") and "min-height: 100dvh" in regla(css, "body")
    assert "flex: 1" in regla(css, "main")


# ---------- cada dato de contacto sale solo si está cargado ----------


@pytest.mark.parametrize("campo,etiqueta", [("whatsapp", "WhatsApp"), ("facebook", "Facebook"), ("instagram", "Instagram"), ("youtube", "YouTube")])
def test_contacto_solo_muestra_el_dato_que_esta_cargado(html_de, campo, etiqueta):
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto = "hola@ejemplo.com"
    ajustes.save()
    assert etiqueta not in html_de("/contacto/").split('class="contacto-datos"')[1].split("</aside>")[0]  # solo está el correo
    valor = "59170000000" if campo == "whatsapp" else f"https://{campo}.com/ejemplo"
    setattr(ajustes, campo, valor)
    ajustes.save()
    assert etiqueta in html_de("/contacto/").split('class="contacto-datos"')[1].split("</aside>")[0]


# ---------- las imágenes de las listas se bajan al acercarse; la de la tarjeta de compra, no ----------


def test_las_portadas_de_las_listas_son_perezosas_y_la_de_la_tarjeta_de_compra_no(client, alumno_en_sesion, alumno, curso_publicado):
    Curso.objects.filter(pk=curso_publicado.pk).update(imagen="portadas/curso-zz99.png")
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado)
    catalogo = client.get("/cursos/").content.decode()
    cuenta = client.get("/cuenta/").content.decode()
    curso = client.get(curso_publicado.get_absolute_url()).content.decode()
    assert re.search(r'<img src="[^"]*portada/[^"]*" alt="" width="960" height="540" loading="lazy"', catalogo)
    assert re.search(r'<img src="[^"]*portada/[^"]*" alt="" width="960" height="540" loading="lazy"', cuenta)
    tarjeta_de_compra = curso.split('class="tarjeta-compra"')[1].split("</div>")[0]
    assert "portada/" in tarjeta_de_compra and 'loading="lazy"' not in tarjeta_de_compra  # es lo primero que se ve: no se retrasa
