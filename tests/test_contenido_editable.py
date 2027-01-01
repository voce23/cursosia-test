"""El contenido de la web que el dueño edita desde el panel: menú, páginas, preguntas frecuentes, testimonios y datos de contacto."""
import importlib

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError

from paginas import models as modelos  # el modelo Testimonio no se importa suelto: pytest lo tomaría por una clase de pruebas
from paginas.models import AjustesSitio, ItemMenu, Pagina, PreguntaFrecuente

pytestmark = pytest.mark.django_db


def etiquetas_del_menu(client, direccion="/"):
    html = client.get(direccion).content.decode()
    menu = html.split('<nav class="menu" aria-label="Principal">')[1].split("</nav>")[0]
    return [texto.split(">")[-1] for texto in menu.split("</a>")[:-1]]


# --- el menú ---


def test_la_migracion_sembro_el_menu_que_ya_tenia_el_sitio(client):
    assert etiquetas_del_menu(client) == ["Inicio", "Cursos", "Acerca de", "Contacto", "Entrar", "Crear cuenta"]


def test_volver_a_correr_la_siembra_no_duplica_nada():
    siembra = importlib.import_module("paginas.migrations.0005_sembrar_menu_y_acerca").sembrar
    antes = (ItemMenu.objects.count(), Pagina.objects.count())
    siembra(apps, None)
    assert (ItemMenu.objects.count(), Pagina.objects.count()) == antes


def test_el_orden_del_menu_se_cambia_desde_el_panel(client):
    ItemMenu.objects.filter(etiqueta="Contacto").update(orden=0)
    assert etiquetas_del_menu(client)[0] == "Contacto"


def test_un_elemento_no_visible_no_sale_en_el_menu(client):
    ItemMenu.objects.filter(etiqueta="Cursos").update(visible=False)
    assert "Cursos" not in etiquetas_del_menu(client)


def test_un_enlace_a_una_pagina_en_borrador_no_sale_en_el_menu(client):
    Pagina.objects.filter(slug="acerca").update(publicada=False)
    assert "Acerca de" not in etiquetas_del_menu(client)


def test_un_enlace_a_otro_sitio_se_abre_aparte_y_sin_pasar_datos(client):
    ItemMenu.objects.create(etiqueta="Blog", destino="externo", url_externa="https://ejemplo.com/blog", orden=9)
    html = client.get("/").content.decode()
    assert '<a href="https://ejemplo.com/blog" target="_blank" rel="noopener noreferrer">Blog</a>' in html


def test_la_etiqueta_de_un_elemento_se_escapa(client):
    ItemMenu.objects.create(etiqueta="<script>alert(1)</script>", destino="inicio", orden=9)
    html = client.get("/").content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_cada_destino_fijo_lleva_a_su_pagina():
    rutas = {destino: ItemMenu(etiqueta="x", destino=destino).url for destino in ("inicio", "cursos", "contacto", "preguntas")}
    assert rutas == {"inicio": "/", "cursos": "/cursos/", "contacto": "/contacto/", "preguntas": "/preguntas/"}


def test_un_elemento_que_lleva_a_una_pagina_exige_elegirla():
    with pytest.raises(ValidationError) as error:
        ItemMenu(etiqueta="x", destino="pagina").full_clean()
    assert "pagina" in error.value.message_dict


def test_un_elemento_que_lleva_a_otro_sitio_exige_la_direccion():
    with pytest.raises(ValidationError) as error:
        ItemMenu(etiqueta="x", destino="externo").full_clean()
    assert "url_externa" in error.value.message_dict


def test_una_direccion_externa_con_javascript_no_pasa_la_validacion():
    with pytest.raises(ValidationError) as error:
        ItemMenu(etiqueta="x", destino="externo", url_externa="javascript:alert(1)").full_clean()
    assert "url_externa" in error.value.message_dict


def test_borrar_una_pagina_quita_su_enlace_del_menu_y_el_sitio_sigue_funcionando(client):
    Pagina.objects.get(slug="acerca").delete()
    assert "Acerca de" not in etiquetas_del_menu(client)
    assert client.get("/").status_code == 200


def test_sin_ningun_elemento_el_sitio_funciona(client):
    ItemMenu.objects.all().delete()
    assert client.get("/").status_code == 200


# --- las páginas ---


@pytest.fixture
def terminos():
    """La página de términos YA existe (la migración 0011 la deja como borrador): aquí se completa y se publica, como haría el dueño."""
    pagina, _ = Pagina.objects.update_or_create(
        slug="terminos", defaults={"titulo": "Términos y condiciones", "contenido": "Primer párrafo.\n\nSegundo párrafo.", "publicada": True, "en_pie": True}
    )
    return pagina


def test_una_pagina_publicada_se_ve_en_su_direccion_con_sus_parrafos(client, terminos):
    html = client.get("/p/terminos/").content.decode()
    assert "<h1>Términos y condiciones</h1>" in html
    assert "<p>Primer párrafo.</p>" in html and "<p>Segundo párrafo.</p>" in html


def test_el_texto_de_una_pagina_no_ejecuta_html(client, terminos):
    terminos.contenido = "<script>alert(1)</script> <b>negrita</b>"
    terminos.save()
    html = client.get("/p/terminos/").content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "<b>negrita</b>" not in html


def test_una_pagina_en_borrador_da_404_al_publico(client, terminos):
    terminos.publicada = False
    terminos.save()
    assert client.get("/p/terminos/").status_code == 404


def test_el_dueño_ve_el_borrador_con_un_aviso(admin_client, terminos):
    terminos.publicada = False
    terminos.save()
    respuesta = admin_client.get("/p/terminos/")
    assert respuesta.status_code == 200
    assert "Borrador" in respuesta.content.decode()


def test_un_alumno_con_sesion_tampoco_ve_el_borrador(alumno_en_sesion, terminos):
    terminos.publicada = False
    terminos.save()
    assert alumno_en_sesion.get("/p/terminos/").status_code == 404


def test_una_pagina_que_no_existe_da_404(client):
    assert client.get("/p/no-existe/").status_code == 404


def test_el_titulo_de_la_pestaña_lleva_el_de_la_pagina_y_el_nombre_del_sitio(client, terminos):
    assert "<title>Términos y condiciones · yase</title>" in client.get("/p/terminos/").content.decode()


def test_la_direccion_corta_de_una_pagina_es_unica(terminos):
    with pytest.raises(ValidationError):
        Pagina(titulo="Otra", slug="terminos").full_clean()


# --- el pie ---


def test_las_paginas_marcadas_para_el_pie_salen_en_el_pie(client, terminos):
    pie = client.get("/").content.decode().split('<footer class="pie">')[1]
    assert '<a href="/p/terminos/">Términos y condiciones</a>' in pie


def test_una_pagina_en_borrador_no_sale_en_el_pie(client, terminos):
    terminos.publicada = False
    terminos.save()
    assert "Términos y condiciones" not in client.get("/").content.decode().split('<footer class="pie">')[1]


def test_una_pagina_no_marcada_para_el_pie_no_sale_en_el_pie(client, terminos):
    terminos.en_pie = False
    terminos.save()
    assert "Términos y condiciones" not in client.get("/").content.decode().split('<footer class="pie">')[1]


def test_el_pie_muestra_el_correo_el_whatsapp_y_las_redes_si_estan_escritos(client):
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto, ajustes.whatsapp = "hola@ejemplo.com", "59171234567"
    ajustes.facebook, ajustes.youtube = "https://facebook.com/cursosia", "https://youtube.com/@cursosia"
    ajustes.save()
    pie = client.get("/").content.decode().split('<footer class="pie">')[1]
    assert 'href="mailto:hola@ejemplo.com"' in pie
    assert 'href="https://wa.me/59171234567"' in pie
    assert 'href="https://facebook.com/cursosia"' in pie and 'href="https://youtube.com/@cursosia"' in pie
    assert "Instagram" not in pie


def test_el_pie_muestra_solo_los_datos_que_estan_escritos(client):
    ajustes = AjustesSitio.cargar()
    ajustes.whatsapp = "59171234567"
    ajustes.save()
    pie = client.get("/").content.decode().split('<footer class="pie">')[1]
    assert "wa.me/59171234567" in pie
    assert "mailto" not in pie and "Facebook" not in pie and "Instagram" not in pie and "YouTube" not in pie


def test_el_pie_no_muestra_lineas_de_contacto_si_no_hay_datos(client):
    pie = client.get("/").content.decode().split('<footer class="pie">')[1]
    assert "mailto" not in pie and "wa.me" not in pie


def test_el_whatsapp_solo_acepta_numeros_con_codigo_de_pais():
    for malo in ("+591 71234567", "71 234", "hola"):
        with pytest.raises(ValidationError):
            AjustesSitio(whatsapp=malo).full_clean()
    AjustesSitio(whatsapp="59171234567").full_clean()


def test_una_red_social_con_javascript_no_pasa_la_validacion():
    with pytest.raises(ValidationError):
        AjustesSitio(facebook="javascript:alert(1)").full_clean()


# --- preguntas frecuentes ---


def test_las_preguntas_visibles_salen_en_su_orden(client):
    PreguntaFrecuente.objects.create(pregunta="¿Segunda?", respuesta="Sí.", orden=2)
    PreguntaFrecuente.objects.create(pregunta="¿Primera?", respuesta="Claro.", orden=1)
    PreguntaFrecuente.objects.create(pregunta="¿Oculta?", respuesta="No.", orden=3, visible=False)
    html = client.get("/preguntas/").content.decode()
    assert html.index("¿Primera?") < html.index("¿Segunda?")
    assert "¿Oculta?" not in html


def test_sin_preguntas_la_pagina_lo_dice(client):
    assert "Todavía no hay preguntas frecuentes." in client.get("/preguntas/").content.decode()


def test_las_respuestas_no_ejecutan_html(client):
    PreguntaFrecuente.objects.create(pregunta="¿Y esto?", respuesta="<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in client.get("/preguntas/").content.decode()


# --- testimonios ---


def test_los_testimonios_visibles_salen_en_el_inicio(client):
    modelos.Testimonio.objects.create(nombre="Lucía", detalle="alumna de Python", texto="Aprendí muchísimo.")
    modelos.Testimonio.objects.create(nombre="Oculto", texto="No me ven.", visible=False)
    html = client.get("/").content.decode()
    assert "Aprendí muchísimo." in html and "Lucía · alumna de Python" in html
    assert "No me ven." not in html


def test_sin_testimonios_el_inicio_no_muestra_la_seccion(client):
    assert "Lo que dicen nuestros alumnos" not in client.get("/").content.decode()


def test_el_texto_de_un_testimonio_no_ejecuta_html(client):
    modelos.Testimonio.objects.create(nombre="X", texto="<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in client.get("/").content.decode()


# --- consultas ---


def test_las_consultas_del_inicio_no_crecen_con_la_cantidad_de_elementos(client, django_assert_num_queries):
    for numero in range(10):
        pagina = Pagina.objects.create(titulo=f"P{numero}", slug=f"p{numero}", publicada=True, en_pie=True)
        ItemMenu.objects.create(etiqueta=f"E{numero}", destino="pagina", pagina=pagina, orden=10 + numero)
        modelos.Testimonio.objects.create(nombre=f"T{numero}", texto="x")
    AjustesSitio.cargar()
    with django_assert_num_queries(5):  # los ajustes, el menú, el pie, los testimonios y los cursos recientes
        assert client.get("/").status_code == 200


# --- el panel ---


def test_el_dueño_crea_una_pagina_desde_el_panel(admin_client):
    admin_client.post("/admin/paginas/pagina/add/", {"titulo": "Datos", "slug": "datos", "contenido": "Texto.", "publicada": "on", "en_pie": "on"})
    pagina = Pagina.objects.get(slug="datos")
    assert pagina.publicada and pagina.en_pie


def test_el_dueño_agrega_un_elemento_al_menu_desde_el_panel(admin_client):
    admin_client.post("/admin/paginas/itemmenu/add/", {"etiqueta": "Preguntas", "destino": "preguntas", "orden": 5, "visible": "on"})
    assert ItemMenu.objects.filter(etiqueta="Preguntas", destino="preguntas").exists()


def test_el_panel_rechaza_un_elemento_de_menu_sin_su_pagina(admin_client):
    respuesta = admin_client.post("/admin/paginas/itemmenu/add/", {"etiqueta": "Rota", "destino": "pagina", "orden": 5, "visible": "on"})
    assert respuesta.status_code == 200
    assert not ItemMenu.objects.filter(etiqueta="Rota").exists()


def test_el_dueño_cambia_el_orden_y_la_visibilidad_del_menu_desde_la_lista(admin_client):
    items = list(ItemMenu.objects.all())
    datos = {"form-TOTAL_FORMS": len(items), "form-INITIAL_FORMS": len(items), "form-MIN_NUM_FORMS": 0, "form-MAX_NUM_FORMS": 1000, "_save": "Guardar"}
    for numero, item in enumerate(items):
        datos.update({f"form-{numero}-id": item.pk, f"form-{numero}-orden": 10 - numero})
        if item.etiqueta != "Cursos":
            datos[f"form-{numero}-visible"] = "on"
    admin_client.post("/admin/paginas/itemmenu/", datos)
    assert not ItemMenu.objects.get(etiqueta="Cursos").visible
    assert ItemMenu.objects.get(etiqueta="Inicio").orden == 10


def test_un_instructor_no_toca_el_contenido_de_la_web(client):
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    ana = get_user_model().objects.create_user(username="ana", password="clave-de-prueba-123", is_staff=True)
    ana.groups.add(Group.objects.get(name="Instructor"))
    client.force_login(ana)
    for direccion in ("pagina", "itemmenu", "preguntafrecuente", "testimonio"):
        assert client.get(f"/admin/paginas/{direccion}/").status_code == 403, direccion
