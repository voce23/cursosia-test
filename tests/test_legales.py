"""Los textos legales (etapa 48): los borradores sembrados, que no se publiquen con huecos, la casilla de aceptar y lo que dicen del sitio."""
import importlib
import re
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from paginas import legales
from paginas.legales import PAGINAS, por_completar
from paginas.models import Pagina

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
CLAVE = "una-clave-larga-y-rara-2026"
DATOS = {"username": "ana", "email": "ana@example.com", "password1": CLAVE, "password2": CLAVE, "acepto": "on"}
SLUGS = ["terminos", "privacidad", "cookies", "reembolsos", "aviso-legal"]


def publicar(slug, contenido="Texto ya completo, sin huecos."):
    """Lo que hace el dueño: llena los huecos y publica."""
    Pagina.objects.filter(slug=slug).update(contenido=contenido, publicada=True)
    return Pagina.objects.get(slug=slug)


# --- contar lo que falta ---


def test_cuenta_cada_parte_por_completar():
    assert por_completar("Hola [COMPLETAR: nombre] y [COMPLETAR: NIT].") == 2


@pytest.mark.parametrize("texto", ["[completar: x]", "[ COMPLETAR: x]", "[Completar: x]", "[\tCOMPLETAR: x]"])
def test_no_importa_si_va_en_mayusculas_o_con_espacios(texto):
    assert por_completar(texto) == 1


@pytest.mark.parametrize("texto", ["", None, "Texto completo.", "Ya se completó todo", "[COMPLETARX: otra cosa]", "COMPLETAR sin corchetes"])
def test_un_texto_sin_marcas_no_tiene_nada_por_completar(texto):
    assert por_completar(texto) == 0


# --- los borradores que deja la migración ---


def test_la_migracion_deja_las_cinco_paginas_legales():
    assert sorted(Pagina.objects.filter(slug__in=SLUGS).values_list("slug", flat=True)) == sorted(SLUGS)


@pytest.mark.parametrize("slug", SLUGS)
def test_cada_pagina_legal_nace_en_borrador_y_para_el_pie(slug):
    pagina = Pagina.objects.get(slug=slug)
    assert pagina.publicada is False and pagina.en_pie is True


@pytest.mark.parametrize("slug", SLUGS)
def test_cada_borrador_trae_huecos_por_llenar_y_el_aviso_de_revisar_con_un_abogado(slug):
    pagina = Pagina.objects.get(slug=slug)
    assert pagina.partes_por_completar >= 2 and "abogado" in pagina.contenido.splitlines()[0]


@pytest.mark.parametrize("slug", SLUGS)
def test_los_textos_son_texto_plano_sin_html(slug):
    assert "<" not in Pagina.objects.get(slug=slug).contenido


def test_los_titulos_y_direcciones_de_los_borradores_no_se_repiten():
    assert len({p[0] for p in PAGINAS}) == len(PAGINAS) == 5 and len({p[1] for p in PAGINAS}) == 5


def test_el_publico_no_ve_los_borradores_ni_aparecen_en_el_pie(client):
    for slug in SLUGS:
        assert client.get(f"/p/{slug}/").status_code == 404
    html = client.get("/").content.decode()
    assert "Términos y condiciones" not in html and "Política de privacidad" not in html


def test_el_dueno_si_ve_el_borrador_con_su_aviso(admin_client):
    respuesta = admin_client.get("/p/terminos/")
    assert respuesta.status_code == 200 and "Borrador" in respuesta.content.decode()


def test_una_pagina_publicada_aparece_en_el_pie(client):
    publicar("terminos")
    assert '<a href="/p/terminos/">Términos y condiciones</a>' in client.get("/").content.decode()


def migracion():
    return importlib.import_module("paginas.migrations.0011_paginas_legales")


def test_sembrar_dos_veces_no_duplica_nada():
    from django.apps import apps

    migracion().sembrar(apps, None)
    migracion().sembrar(apps, None)
    assert Pagina.objects.filter(slug__in=SLUGS).count() == 5


def test_sembrar_no_pisa_una_pagina_que_el_dueno_ya_escribio():
    from django.apps import apps

    Pagina.objects.filter(slug="terminos").update(titulo="Mis reglas", contenido="Lo escribí yo.", publicada=True)
    migracion().sembrar(apps, None)
    pagina = Pagina.objects.get(slug="terminos")
    assert (pagina.titulo, pagina.contenido, pagina.publicada) == ("Mis reglas", "Lo escribí yo.", True)


# --- no se publica con huecos ---


def test_una_pagina_con_huecos_no_se_puede_publicar():
    pagina = Pagina.objects.get(slug="terminos")
    pagina.publicada = True
    with pytest.raises(ValidationError) as error:
        pagina.full_clean()
    assert "publicada" in error.value.message_dict and "Todavía quedan" in error.value.message_dict["publicada"][0]


def test_el_aviso_dice_cuantas_partes_faltan():
    pagina = Pagina(titulo="X", slug="x", contenido="[COMPLETAR: a] y [COMPLETAR: b]", publicada=True)
    with pytest.raises(ValidationError) as error:
        pagina.full_clean()
    assert "quedan 2 partes" in error.value.message_dict["publicada"][0]


def test_un_borrador_con_huecos_se_guarda_sin_problema():
    Pagina(titulo="X", slug="x", contenido="[COMPLETAR: a]", publicada=False).full_clean()


def test_una_pagina_completa_se_publica_sin_problema():
    Pagina(titulo="X", slug="x", contenido="Todo lleno.", publicada=True).full_clean()


def test_desde_el_panel_no_se_publica_con_huecos_y_la_pagina_sigue_en_borrador(admin_client):
    pagina = Pagina.objects.get(slug="terminos")
    datos = {"titulo": pagina.titulo, "slug": pagina.slug, "contenido": pagina.contenido, "publicada": "on", "en_pie": "on"}
    respuesta = admin_client.post(reverse("admin:paginas_pagina_change", args=[pagina.pk]), datos)
    pagina.refresh_from_db()
    assert respuesta.status_code == 200 and "Todavía quedan" in respuesta.content.decode() and pagina.publicada is False


def test_desde_el_panel_se_publica_cuando_ya_no_quedan_huecos(admin_client):
    pagina = Pagina.objects.get(slug="terminos")
    datos = {"titulo": pagina.titulo, "slug": pagina.slug, "contenido": "Ya lo completé todo.", "publicada": "on", "en_pie": "on"}
    respuesta = admin_client.post(reverse("admin:paginas_pagina_change", args=[pagina.pk]), datos)
    pagina.refresh_from_db()
    assert respuesta.status_code == 302 and pagina.publicada is True


def test_la_lista_del_panel_muestra_cuantas_partes_faltan(admin_client):
    Pagina.objects.filter(slug="aviso-legal").update(contenido="Listo, sin marcas.")
    html = admin_client.get(reverse("admin:paginas_pagina_changelist")).content.decode()
    assert "por completar" in html.lower() and re.search(r"\d+ partes", html) and "—" in html


def test_la_lista_habla_en_singular_cuando_falta_una(admin_client):
    Pagina.objects.filter(slug="aviso-legal").update(contenido="Falta [COMPLETAR: un dato].")
    assert "1 parte<" in admin_client.get(reverse("admin:paginas_pagina_changelist")).content.decode()


# --- aceptar los términos al crear la cuenta ---


def test_la_pagina_de_registro_pide_aceptar_los_terminos(client):
    html = client.get("/registro/").content.decode()
    assert 'name="acepto"' in html and "Acepto los términos y condiciones y la política de privacidad" in html


def test_sin_aceptar_no_se_crea_la_cuenta(client):
    datos = {k: v for k, v in DATOS.items() if k != "acepto"}
    respuesta = client.post("/registro/", datos)
    assert respuesta.status_code == 200 and "tienes que aceptar los términos" in respuesta.content.decode()
    assert not Usuario.objects.filter(username="ana").exists()


def test_aceptando_se_crea_la_cuenta_y_se_guarda_cuando_acepto(client):
    antes = timezone.now()
    respuesta = client.post("/registro/", DATOS)
    ana = Usuario.objects.get(username="ana")
    assert respuesta.status_code == 302 and ana.acepto_terminos_el is not None and antes <= ana.acepto_terminos_el <= timezone.now()


def test_una_cuenta_creada_por_el_dueno_no_trae_fecha_de_aceptacion():
    assert Usuario.objects.create_user(username="beto", password=CLAVE).acepto_terminos_el is None


def test_la_fecha_de_aceptacion_se_ve_en_la_ficha_del_usuario_pero_no_se_edita(admin_client, client):
    client.post("/registro/", DATOS)
    ana = Usuario.objects.get(username="ana")
    html = admin_client.get(reverse("admin:cuentas_usuario_change", args=[ana.pk])).content.decode()
    assert "aceptó los términos el" in html.lower() and 'name="acepto_terminos_el"' not in html


def test_el_formulario_no_acepta_una_fecha_inventada_por_quien_se_registra(client):
    client.post("/registro/", {**DATOS, "acepto_terminos_el": "2001-01-01 00:00:00"})
    assert Usuario.objects.get(username="ana").acepto_terminos_el.year == timezone.now().year


def test_el_registro_enlaza_solo_las_paginas_legales_publicadas_que_aplican(client):
    publicar("terminos")
    publicar("privacidad")
    publicar("cookies")
    publicar("reembolsos")
    publicar("aviso-legal")
    html = client.get("/registro/").content.decode()
    zona = html[html.index("Léelos aquí"):html.index("Crear mi cuenta</button>")]
    assert "/p/terminos/" in zona and "/p/privacidad/" in zona and "/p/cookies/" in zona
    assert "/p/reembolsos/" not in zona and "/p/aviso-legal/" not in zona


def test_los_enlaces_del_registro_se_abren_aparte_para_no_perder_lo_escrito(client):
    publicar("terminos")
    zona = client.get("/registro/").content.decode()
    assert 'href="/p/terminos/" target="_blank" rel="noopener"' in zona


def test_la_casilla_de_aceptar_lleva_su_estilo_y_ese_estilo_existe(client):
    from pathlib import Path

    html = client.get("/registro/").content.decode()
    assert re.search(r'class="campo campo-casilla"', html)
    assert ".campo-casilla" in (Path(__file__).resolve().parent.parent / "static" / "css" / "estilos.css").read_text()


def test_sin_paginas_publicadas_el_registro_no_muestra_enlaces_rotos(client):
    assert "Léelos aquí" not in client.get("/registro/").content.decode()


# --- la compra ---


def zona_de_compra(html):
    """Solo lo que está junto al botón de comprar: el pie de página también lista las páginas legales y taparía un fallo."""
    return html[html.index('class="sin-video aviso-pago"'):html.index("Contenido del curso")]


def test_el_curso_de_pago_enlaza_la_politica_de_reembolsos_junto_al_boton_de_comprar(client, curso_de_pago):
    publicar("reembolsos")
    assert '<a href="/p/reembolsos/">Política de reembolsos</a>' in zona_de_compra(client.get(curso_de_pago.get_absolute_url()).content.decode())


def test_junto_al_boton_de_comprar_solo_se_enlazan_los_reembolsos_y_no_otras_paginas_legales(client, curso_de_pago):
    for slug in SLUGS:
        publicar(slug)
    zona = zona_de_compra(client.get(curso_de_pago.get_absolute_url()).content.decode())
    assert "/p/reembolsos/" in zona and "/p/terminos/" not in zona and "/p/privacidad/" not in zona


def test_sin_publicar_los_reembolsos_el_curso_no_enlaza_nada_roto(client, curso_de_pago):
    assert "/p/reembolsos/" not in client.get(curso_de_pago.get_absolute_url()).content.decode()


def test_el_curso_gratis_no_habla_de_reembolsos(client, curso_publicado):
    publicar("reembolsos")
    assert 'href="/p/reembolsos/">Política de reembolsos</a> ·' not in client.get(curso_publicado.get_absolute_url()).content.decode()


# --- lo que los textos dicen del sitio tiene que ser cierto ---


def test_las_cookies_que_el_texto_nombra_son_las_que_pone_el_sitio(settings):
    texto = Pagina.objects.get(slug="cookies").contenido
    assert settings.SESSION_COOKIE_NAME in texto and settings.CSRF_COOKIE_NAME in texto


def test_los_plazos_de_las_cookies_del_texto_son_los_de_los_ajustes(settings):
    texto = Pagina.objects.get(slug="cookies").contenido
    assert settings.SESSION_COOKIE_AGE == 14 * 24 * 3600 and "vence sola a las 2 semanas" in texto  # ojo: «52 semanas» también contiene «2 semanas»
    assert settings.CSRF_COOKIE_AGE == 52 * 7 * 24 * 3600 and "52 semanas" in texto


def test_el_sitio_solo_pone_las_cookies_que_dice_la_politica(client):
    Usuario.objects.create_user(username="ana", password=CLAVE)
    client.get("/entrar/")
    client.post("/entrar/", {"username": "ana", "password": CLAVE})
    client.get("/cuenta/")
    client.get("/cursos/")
    client.get("/contacto/")
    assert set(client.cookies.keys()) <= {"sessionid", "csrftoken"}


def test_las_paginas_no_cargan_scripts_de_terceros(client, curso_publicado):
    for ruta in ("/", "/cursos/", "/registro/", "/contacto/", curso_publicado.get_absolute_url()):
        assert not re.search(r"<script[^>]+src=", client.get(ruta).content.decode()), ruta


def test_la_politica_de_privacidad_nombra_los_datos_que_el_sitio_de_verdad_guarda():
    texto = Pagina.objects.get(slug="privacidad").contenido.lower()
    for dato in ("contraseña", "correo", "comprobante", "contacto", "avance", "dirección ip"):
        assert dato in texto, dato


def test_la_politica_de_privacidad_cuenta_los_intentos_que_se_guardan_y_por_cuanto_tiempo():
    from datetime import timedelta
    from cuentas.limites import RETENCION
    texto = Pagina.objects.get(slug="privacidad").contenido
    assert "Intentos para frenar abusos" in texto and "se borran solos a las 24 horas" in texto.lower() and "huella" in texto
    assert RETENCION == timedelta(hours=24)  # si cambia el tiempo que se guardan, este texto también debe cambiar


def test_la_politica_de_privacidad_dice_que_los_instructores_no_ven_los_pagos():
    assert "instructores no ven los pagos" in Pagina.objects.get(slug="privacidad").contenido


def test_los_terminos_describen_el_flujo_de_pago_real():
    texto = Pagina.objects.get(slug="terminos").contenido
    assert "comprobante" in texto and "aprobamos el pago" in texto and "monto es el que se te mostró" in texto


def test_el_texto_de_las_paginas_legales_no_lleva_secretos_ni_direcciones_reales():
    for _, _, texto in PAGINAS:
        assert not re.search(r"@[a-z0-9-]+\.[a-z]{2,}", texto) and "yase.my" not in texto and "http" not in texto
