"""Importar lecciones desde una lista (etapa 43): leer, revisar sin duplicar, importar y el panel."""
import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test.utils import CaptureQueriesContext

from cursos import importar as imp
from cursos.importar import ERROR, NUEVA, REPETIDA, analizar, importar
from cursos.models import Curso, Leccion, Modulo
from cursos.roles import GRUPO_INSTRUCTOR

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
V1 = "jNQXAC9IVRw"
V2 = "dQw4w9WgXcQ"
V3 = "9bZkp7q19f0"


@pytest.fixture
def mod(curso_publicado):
    """El primer módulo del curso publicado: tiene 2 lecciones (orden 1 y 2); el curso tiene otro módulo con 2 más."""
    return curso_publicado.modulos.first()


@pytest.fixture
def otro_mod(curso_publicado):
    return curso_publicado.modulos.last()


def estados(resultado):
    return [una.estado for una in resultado.lineas]


def una(texto, modulo):
    return analizar(texto, modulo).lineas[0]


# ---------- cómo se lee cada línea ----------

def test_una_linea_con_las_tres_partes_separadas_por_barra(mod):
    linea = una(f"Bienvenida | https://youtu.be/{V1} | 5", mod)
    assert (linea.titulo, linea.enlace, linea.minutos, linea.estado) == ("Bienvenida", f"https://youtu.be/{V1}", 5, NUEVA)


def test_una_linea_separada_por_tabulaciones_como_sale_de_una_hoja_de_calculo(mod):
    linea = una(f"Bienvenida\thttps://youtu.be/{V1}\t5", mod)
    assert (linea.titulo, linea.enlace, linea.minutos) == ("Bienvenida", f"https://youtu.be/{V1}", 5)


def test_una_linea_con_solo_el_titulo(mod):
    linea = una("Una lección sin video todavía", mod)
    assert (linea.titulo, linea.enlace, linea.minutos, linea.estado) == ("Una lección sin video todavía", "", 0, NUEVA)


def test_titulo_y_enlace_sin_minutos(mod):
    assert una(f"Hola | https://youtu.be/{V1}", mod).minutos == 0


def test_los_espacios_alrededor_de_cada_parte_se_quitan(mod):
    linea = una(f"   Hola   |   https://youtu.be/{V1}   |   7   ", mod)
    assert (linea.titulo, linea.enlace, linea.minutos) == ("Hola", f"https://youtu.be/{V1}", 7)


def test_un_titulo_con_barra_vertical_no_cabe_y_se_dice(mod):
    linea = una("a | b | c | d", mod)
    assert linea.estado == ERROR and "Sobran separadores" in linea.motivo


def test_las_lineas_en_blanco_se_ignoran_pero_la_numeracion_es_la_de_la_lista(mod):
    resultado = analizar("Uno\n\n   \nDos\n", mod)
    assert [(l.numero, l.titulo) for l in resultado.lineas] == [(1, "Uno"), (4, "Dos")]


def test_los_titulos_y_enlaces_conservan_mayusculas_y_tildes(mod):
    assert una("¿Qué es PYTHON?", mod).titulo == "¿Qué es PYTHON?"


# ---------- lo que es un error ----------

@pytest.mark.parametrize(
    "texto, fragmento",
    [
        (f"| https://youtu.be/{V1} | 5", "Falta el título"),
        ("a" * 121, "máximo es 120"),
        ("Hola | www.ejemplo.com", "no es válido"),
        ("Hola | ejemplo", "no es válido"),
        ("Hola | javascript:alert(1)", "no es válido"),
        ("Hola | ftp://ejemplo.com/video", "no es válido"),
        ("Hola | https://youtube.com/playlist?list=PL123", "no reconozco el video"),
        ("Hola | https://www.youtube.com/watch?v=corto", "no reconozco el video"),
        ("Hola | https://ejemplo.com/" + "a" * 200, "demasiado largo"),
        (f"Hola | https://youtu.be/{V1} | 7 min", "número entero"),
        (f"Hola | https://youtu.be/{V1} | -3", "número entero"),
        (f"Hola | https://youtu.be/{V1} | 2.5", "número entero"),
        (f"Hola | https://youtu.be/{V1} | ²", "número entero"),
        (f"Hola | https://youtu.be/{V1} | 32768", "no pueden pasar de 32767"),
        (f"Hola | https://youtu.be/{V1} | 123456", "número entero"),
    ],
)
def test_lo_que_esta_mal_se_marca_como_error_con_su_motivo(mod, texto, fragmento):
    linea = una(texto, mod)
    assert linea.estado == ERROR
    assert fragmento in linea.motivo


def test_los_minutos_en_el_limite_son_validos(mod):
    assert una(f"Hola | https://youtu.be/{V1} | 32767", mod).estado == NUEVA
    assert una(f"Hola | https://youtu.be/{V1} | 0", mod).minutos == 0


def test_un_titulo_de_exactamente_120_letras_es_valido(mod):
    assert una("a" * 120, mod).estado == NUEVA


def test_un_enlace_que_no_es_de_youtube_se_acepta(mod):
    assert una("Hola | https://vimeo.com/123456", mod).estado == NUEVA


def test_una_linea_con_error_sigue_siendo_error_aunque_su_video_ya_este_en_el_curso(mod):
    dar_video(mod.lecciones.first(), V1)
    linea = una(f"| https://youtu.be/{V1}", mod)  # le falta el título Y su video ya está: se dice lo primero que hay que arreglar
    assert linea.estado == ERROR and "Falta el título" in linea.motivo


def test_una_linea_con_error_no_reserva_su_video_para_que_las_siguientes_queden_repetidas(mod):
    resultado = analizar(f"Mala | https://youtu.be/{V2} | siete\nBuena | https://youtu.be/{V2} | 7", mod)
    assert estados(resultado) == [ERROR, NUEVA]  # la primera no se va a crear: la segunda sí


def test_un_error_no_impide_importar_las_otras_lineas(mod):
    resultado = analizar(f"Buena | https://youtu.be/{V1}\n| sin título\nOtra buena", mod)
    assert estados(resultado) == [NUEVA, ERROR, NUEVA]


def test_el_maximo_por_importacion_es_de_200_lecciones():
    assert imp.MAXIMO_DE_LINEAS == 200  # lo dicen la página y la documentación


def test_demasiadas_lineas_se_rechazan_con_un_aviso_y_sin_revisar_ninguna(mod):
    resultado = analizar("\n".join(f"Lección {n}" for n in range(201)), mod)
    assert resultado.lineas == [] and "Pegaste 201 lecciones: el máximo por importación es 200." in resultado.aviso


def test_justo_el_maximo_de_lineas_se_acepta(mod):
    resultado = analizar("\n".join(f"Lección {n}" for n in range(imp.MAXIMO_DE_LINEAS)), mod)
    assert len(resultado.lineas) == imp.MAXIMO_DE_LINEAS and resultado.aviso == ""


def test_un_texto_gigante_se_rechaza(mod):
    resultado = analizar("a" * (imp.MAXIMO_DE_CARACTERES + 1), mod)
    assert resultado.lineas == [] and "demasiado largo" in resultado.aviso


@pytest.mark.parametrize("texto", ["", "   ", "\n\n  \n"])
def test_una_lista_vacia_dice_que_no_hay_nada_que_importar(mod, texto):
    assert "nada que importar" in analizar(texto, mod).aviso


# ---------- sin duplicar ----------

def dar_video(leccion, video):
    leccion.url_video = f"https://www.youtube.com/watch?v={video}"
    leccion.save()


@pytest.mark.parametrize(
    "enlace",
    [
        "https://www.youtube.com/watch?v={v}",
        "https://youtu.be/{v}",
        "https://www.youtube.com/embed/{v}",
        "https://youtube.com/shorts/{v}",
        "https://m.youtube.com/watch?v={v}&t=30s",
        "https://www.youtube-nocookie.com/embed/{v}",
    ],
)
def test_el_mismo_video_de_youtube_es_repetido_sea_cual_sea_la_forma_del_enlace(mod, enlace):
    dar_video(mod.lecciones.first(), V1)
    linea = una("Otra vez | " + enlace.format(v=V1), mod)
    assert linea.estado == REPETIDA
    assert mod.lecciones.first().titulo in linea.motivo  # dice cuál lección ya lo tiene


def test_un_video_que_ya_esta_en_otro_modulo_del_mismo_curso_tambien_es_repetido(mod, otro_mod):
    dar_video(otro_mod.lecciones.first(), V1)
    assert una(f"Hola | https://youtu.be/{V1}", mod).estado == REPETIDA


def test_el_mismo_video_en_otro_curso_no_es_repetido(mod):
    ajeno = Curso.objects.create(titulo="Otro", slug="otro", resumen="x")
    modulo_ajeno = Modulo.objects.create(curso=ajeno, titulo="M", orden=1)
    dar_video(Leccion.objects.create(modulo=modulo_ajeno, titulo="L", orden=1), V1)
    assert una(f"Hola | https://youtu.be/{V1}", mod).estado == NUEVA


def test_un_video_distinto_no_es_repetido(mod):
    dar_video(mod.lecciones.first(), V1)
    assert una(f"Hola | https://youtu.be/{V2}", mod).estado == NUEVA


def test_el_mismo_video_dos_veces_en_la_lista_solo_se_crea_la_primera(mod):
    resultado = analizar(f"Uno | https://youtu.be/{V1}\nDos | https://www.youtube.com/watch?v={V1}", mod)
    assert estados(resultado) == [NUEVA, REPETIDA]
    assert "línea 1" in resultado.lineas[1].motivo


def test_un_enlace_que_no_es_de_youtube_se_compara_por_su_direccion(mod):
    resultado = analizar("Uno | https://vimeo.com/1\nDos | https://vimeo.com/1/\nTres | https://vimeo.com/2", mod)
    assert estados(resultado) == [NUEVA, REPETIDA, NUEVA]  # la barra final no cuenta


def test_un_enlace_que_no_es_de_youtube_ya_existente_es_repetido(mod):
    leccion = mod.lecciones.first()
    leccion.url_video = "https://vimeo.com/55"
    leccion.save()
    assert una("Hola | https://vimeo.com/55", mod).estado == REPETIDA


@pytest.mark.parametrize("titulo", ["Primeros pasos: lección 1", "primeros pasos: LECCIÓN 1", "  Primeros   pasos:  lección 1  "])
def test_sin_enlace_el_mismo_titulo_en_el_modulo_es_repetido_sin_importar_mayusculas_ni_espacios(mod, titulo):
    assert una(titulo, mod).estado == REPETIDA


def test_sin_enlace_el_mismo_titulo_en_otro_modulo_no_es_repetido(mod, otro_mod):
    titulo_de_otro = otro_mod.lecciones.first().titulo
    assert una(titulo_de_otro, mod).estado == NUEVA


def test_sin_enlace_el_mismo_titulo_dos_veces_en_la_lista_solo_se_crea_la_primera(mod):
    assert estados(analizar("Nueva lección\nnueva   LECCIÓN", mod)) == [NUEVA, REPETIDA]


def test_con_enlace_nuevo_un_titulo_igual_al_de_una_leccion_existente_si_se_crea(mod):
    titulo = mod.lecciones.first().titulo
    assert una(f"{titulo} | https://youtu.be/{V3}", mod).estado == NUEVA  # lo que manda es el video


def test_las_lecciones_sin_video_del_curso_no_estorban_a_los_enlaces(mod):
    assert una(f"Hola | https://youtu.be/{V1}", mod).estado == NUEVA  # ninguna lección del curso tiene video


def test_revisar_no_escribe_nada(mod):
    antes = Leccion.objects.count()
    analizar(f"Uno | https://youtu.be/{V1}\nDos", mod)
    assert Leccion.objects.count() == antes


def test_revisar_gasta_las_mismas_consultas_con_pocas_lineas_que_con_muchas(mod):
    with CaptureQueriesContext(connection) as pocas:
        analizar("Una", mod)
    with CaptureQueriesContext(connection) as muchas:
        analizar("\n".join(f"Lección {n} | https://youtu.be/{n:011d}" for n in range(150)), mod)
    assert len(muchas) == len(pocas) == 1


# ---------- importar ----------

def test_importar_crea_las_lecciones_nuevas_con_sus_datos(mod):
    creadas, _ = importar(mod, f"Bienvenida | https://youtu.be/{V1} | 5\nSin video")
    assert [(l.titulo, l.url_video, l.minutos) for l in creadas] == [("Bienvenida", f"https://youtu.be/{V1}", 5), ("Sin video", "", 0)]
    assert all(l.pk and l.modulo_id == mod.pk and l.contenido == "" for l in creadas)


def test_las_lecciones_importadas_van_al_final_del_modulo_en_el_orden_de_la_lista(mod):
    importar(mod, "Tres\nCuatro\nCinco")
    assert list(mod.lecciones.values_list("titulo", "orden")) == [
        ("Primeros pasos: lección 1", 1), ("Primeros pasos: lección 2", 2), ("Tres", 3), ("Cuatro", 4), ("Cinco", 5),
    ]


def test_en_un_modulo_vacio_el_orden_empieza_en_uno(curso_publicado):
    vacio = Modulo.objects.create(curso=curso_publicado, titulo="Vacío", orden=9)
    importar(vacio, "A\nB")
    assert list(vacio.lecciones.values_list("orden", flat=True)) == [1, 2]


def test_el_orden_sigue_despues_del_mayor_aunque_haya_huecos(mod):
    ultima = mod.lecciones.last()
    ultima.orden = 10
    ultima.save()
    importar(mod, "Nueva")
    assert mod.lecciones.get(titulo="Nueva").orden == 11


def test_importar_no_toca_las_lecciones_que_ya_estaban(mod):
    antes = list(mod.lecciones.values_list("pk", "titulo", "orden", "url_video"))
    importar(mod, "Nueva")
    assert list(mod.lecciones.filter(pk__in=[a[0] for a in antes]).values_list("pk", "titulo", "orden", "url_video")) == antes


def test_importar_la_misma_lista_dos_veces_no_duplica_nada(mod):
    lista = f"Uno | https://youtu.be/{V1} | 3\nDos | https://youtu.be/{V2}\nTres sin video"
    primera, _ = importar(mod, lista)
    segunda, resultado = importar(mod, lista)
    assert len(primera) == 3 and segunda == []
    assert estados(resultado) == [REPETIDA, REPETIDA, REPETIDA]
    assert mod.lecciones.count() == 5


def test_importar_omite_repetidas_y_errores_pero_crea_el_resto(mod):
    dar_video(mod.lecciones.first(), V1)
    creadas, resultado = importar(mod, f"Repetida | https://youtu.be/{V1}\n| sin título\nBuena | https://youtu.be/{V2}")
    assert [l.titulo for l in creadas] == ["Buena"]
    assert estados(resultado) == [REPETIDA, ERROR, NUEVA]


def test_importar_una_lista_solo_con_errores_no_crea_nada(mod):
    creadas, resultado = importar(mod, "| a\nHola | nada")
    assert creadas == [] and len(resultado.errores) == 2


def test_importar_es_todo_o_nada_si_algo_falla_a_la_mitad(mod, monkeypatch):
    original = Leccion.objects.bulk_create

    def falla(objetos, *args, **kwargs):
        original(objetos[:1])  # alcanza a crear una...
        raise RuntimeError("se cayó")  # ...y se cae

    monkeypatch.setattr(Leccion.objects, "bulk_create", falla)
    antes = Leccion.objects.count()
    with pytest.raises(RuntimeError):
        importar(mod, "Uno\nDos\nTres")
    assert Leccion.objects.count() == antes  # la transacción deshizo la que sí se había creado


def test_importar_bloquea_el_curso_para_que_dos_importaciones_se_turnen(mod, monkeypatch):
    bloqueos = []
    original = Curso.objects.select_for_update

    def espiar(*args, **kwargs):
        bloqueos.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(Curso.objects, "select_for_update", espiar)
    importar(mod, "Una")
    assert bloqueos == [True]


def test_un_modulo_sin_sitio_para_mas_lecciones_no_importa_nada(mod, monkeypatch):
    monkeypatch.setattr(imp, "MAXIMO_DE_ORDEN", 3)  # el módulo ya tiene 2: caben 1, no 2
    creadas, resultado = importar(mod, "Una\nDos")
    assert creadas == [] and "no tiene sitio" in resultado.aviso and mod.lecciones.count() == 2


def test_una_leccion_importada_con_video_de_youtube_se_incrusta_como_cualquier_otra(mod):
    (creada,), _ = importar(mod, f"Con video | https://youtu.be/{V1}")
    assert creada.video_id == V1


# ---------- el panel ----------

def url(modulo):
    return f"/admin/cursos/modulo/{modulo.pk}/importar/"


def instructor_de(curso, nombre="ines"):
    usuario = Usuario.objects.create_user(username=nombre, password="clave-de-prueba-123", is_staff=True)
    usuario.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    curso.instructor = usuario
    curso.save()
    return usuario


@pytest.mark.panel
def test_el_dueno_ve_la_pagina_de_importar(admin_client, mod):
    respuesta = admin_client.get(url(mod))
    html = respuesta.content.decode()
    assert respuesta.status_code == 200
    assert "título | enlace del video | minutos" in html and "Revisar" in html
    assert "Importar" not in html.split("Revisar")[0].split("<form")[-1]  # todavía no hay nada que importar


@pytest.mark.panel
def test_la_ficha_del_modulo_tiene_el_boton_importar_lecciones(admin_client, mod):
    html = admin_client.get(f"/admin/cursos/modulo/{mod.pk}/change/").content.decode()
    assert f'href="{url(mod)}"' in html and "Importar lecciones" in html


@pytest.mark.panel
def test_al_agregar_un_modulo_no_hay_boton_importar(admin_client):
    assert "Importar lecciones" not in admin_client.get("/admin/cursos/modulo/add/").content.decode()


@pytest.mark.panel
def test_revisar_muestra_la_tabla_y_no_crea_nada(admin_client, mod):
    antes = Leccion.objects.count()
    texto = f"Uno | https://youtu.be/{V1} | 4\nSin video\n| roto"
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": texto}).content.decode()
    assert "<strong>2</strong> nuevas" in html and "<strong>1</strong> con error" in html
    assert "Se crea" in html and "Falta el título" in html
    assert 'value="Importar 2 lecciones"' in html
    assert Leccion.objects.count() == antes


@pytest.mark.panel
def test_la_revision_conserva_el_texto_y_ofrece_importar_exactamente_ese_texto(admin_client, mod):
    texto = "Uno\nDos"
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": texto}).content.decode()
    assert '<input type="hidden" name="texto" value="Uno\nDos">' in html
    assert ">Uno\nDos</textarea>" in html


@pytest.mark.panel
def test_una_lista_sin_nada_nuevo_no_ofrece_importar(admin_client, mod):
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": mod.lecciones.first().titulo}).content.decode()
    assert "No hay nada nuevo que importar" in html and 'value="Importar' not in html


@pytest.mark.panel
def test_importar_desde_el_panel_crea_las_lecciones_y_vuelve_a_la_ficha_con_un_mensaje(admin_client, mod):
    texto = f"Uno | https://youtu.be/{V1}\nDos\nUno de nuevo | https://www.youtube.com/watch?v={V1}\n| roto"
    respuesta = admin_client.post(url(mod), {"accion": "importar", "texto": texto}, follow=True)
    assert respuesta.redirect_chain == [(f"/admin/cursos/modulo/{mod.pk}/change/", 302)]
    assert "Se importaron 2 lecciones (1 omitidas por repetidas, 1 con error)." in respuesta.content.decode()
    assert list(mod.lecciones.values_list("titulo", flat=True))[-2:] == ["Uno", "Dos"]


@pytest.mark.panel
def test_con_una_sola_leccion_el_mensaje_va_en_singular(admin_client, mod):
    html = admin_client.post(url(mod), {"accion": "importar", "texto": "Única"}, follow=True).content.decode()
    assert "Se importó 1 lección." in html


@pytest.mark.panel
def test_importar_sin_nada_nuevo_avisa_y_no_falla(admin_client, mod):
    respuesta = admin_client.post(url(mod), {"accion": "importar", "texto": mod.lecciones.first().titulo})
    assert respuesta.status_code == 200
    assert "No se creó ninguna lección." in respuesta.content.decode()


@pytest.mark.panel
def test_pulsar_importar_dos_veces_seguidas_no_duplica(admin_client, mod):
    datos = {"accion": "importar", "texto": f"Uno | https://youtu.be/{V1}\nDos"}
    admin_client.post(url(mod), datos)
    admin_client.post(url(mod), datos)
    assert mod.lecciones.filter(titulo__in=["Uno", "Dos"]).count() == 2


@pytest.mark.panel
def test_lo_importado_queda_en_el_historial_del_panel(admin_client, mod):
    admin_client.post(url(mod), {"accion": "importar", "texto": "Uno\nDos"})
    entradas = LogEntry.objects.filter(change_message__contains="Importada desde una lista")
    assert entradas.count() == 2
    assert {e.object_repr for e in entradas} == {"Uno", "Dos"}


@pytest.mark.panel
def test_un_titulo_con_codigo_se_muestra_escapado_en_la_revision(admin_client, mod):
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": "<script>alert(1)</script> | https://youtu.be/" + V1}).content.decode()
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


@pytest.mark.panel
def test_el_texto_con_comillas_no_rompe_el_campo_oculto(admin_client, mod):
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": 'Dice "hola"'}).content.decode()
    assert 'value="Dice &quot;hola&quot;"' in html


@pytest.mark.panel
def test_una_lista_demasiado_larga_muestra_el_aviso_en_la_pagina(admin_client, mod):
    texto = "\n".join(f"L{n}" for n in range(imp.MAXIMO_DE_LINEAS + 1))
    html = admin_client.post(url(mod), {"accion": "revisar", "texto": texto}).content.decode()
    assert "máximo por importación es 200" in html and "Se crea" not in html


@pytest.mark.panel
def test_el_dueno_importa_a_cualquier_modulo(admin_client, otro_mod):
    assert admin_client.post(url(otro_mod), {"accion": "importar", "texto": "Nueva"}).status_code == 302
    assert otro_mod.lecciones.filter(titulo="Nueva").exists()


@pytest.mark.panel
def test_el_instructor_del_curso_importa_en_sus_modulos(client, curso_publicado, mod):
    client.force_login(instructor_de(curso_publicado))
    assert client.get(url(mod)).status_code == 200
    assert client.post(url(mod), {"accion": "importar", "texto": "Nueva"}).status_code == 302
    assert mod.lecciones.filter(titulo="Nueva").exists()


@pytest.mark.panel
def test_el_instructor_ve_el_boton_en_la_ficha_de_su_modulo(client, curso_publicado, mod):
    client.force_login(instructor_de(curso_publicado))
    assert "Importar lecciones" in client.get(f"/admin/cursos/modulo/{mod.pk}/change/").content.decode()


@pytest.mark.panel
def test_un_instructor_no_puede_importar_en_el_modulo_de_otro_curso(client, curso_publicado, mod):
    ajeno = Curso.objects.create(titulo="Ajeno", slug="ajeno", resumen="x")
    instructor_de(ajeno)  # el instructor de OTRO curso
    client.force_login(Usuario.objects.get(username="ines"))
    antes = Leccion.objects.count()
    assert client.get(url(mod)).status_code == 404  # para él ese módulo «no existe»
    assert client.post(url(mod), {"accion": "importar", "texto": "Colada"}).status_code == 404
    assert Leccion.objects.count() == antes


@pytest.mark.panel
def test_quien_no_puede_agregar_lecciones_no_importa(client, curso_publicado, mod):
    usuario = instructor_de(curso_publicado)
    usuario.groups.clear()
    usuario.user_permissions.add(*Permission.objects.filter(codename__in=["view_modulo", "change_modulo"]))  # puede cambiar módulos, no agregar lecciones
    client.force_login(usuario)
    assert client.get(url(mod)).status_code == 403
    assert client.post(url(mod), {"accion": "importar", "texto": "Colada"}).status_code == 403
    assert not mod.lecciones.filter(titulo="Colada").exists()


@pytest.mark.panel
def test_quien_puede_agregar_lecciones_pero_no_cambiar_modulos_no_importa(client, curso_publicado, mod):
    usuario = instructor_de(curso_publicado)
    usuario.groups.clear()
    usuario.user_permissions.add(*Permission.objects.filter(codename__in=["view_modulo", "add_leccion"]))  # agrega lecciones, pero no cambia el módulo
    client.force_login(usuario)
    assert client.get(url(mod)).status_code == 403
    assert client.post(url(mod), {"accion": "importar", "texto": "Colada"}).status_code == 403
    assert not mod.lecciones.filter(titulo="Colada").exists()


@pytest.mark.panel
def test_quien_no_puede_agregar_lecciones_no_ve_el_boton(client, curso_publicado, mod):
    usuario = instructor_de(curso_publicado)
    usuario.groups.clear()
    usuario.user_permissions.add(*Permission.objects.filter(codename__in=["view_modulo", "change_modulo"]))
    client.force_login(usuario)
    assert "Importar lecciones" not in client.get(f"/admin/cursos/modulo/{mod.pk}/change/").content.decode()


@pytest.mark.panel
def test_un_alumno_y_un_anonimo_no_entran(client, alumno, mod):
    assert client.get(url(mod)).status_code == 302  # al acceso del panel
    client.force_login(alumno)
    assert client.get(url(mod)).status_code == 302
    assert client.post(url(mod), {"accion": "importar", "texto": "Colada"}).status_code == 302
    assert not mod.lecciones.filter(titulo="Colada").exists()


@pytest.mark.panel
def test_un_modulo_que_no_existe_da_404(admin_client):
    assert admin_client.get("/admin/cursos/modulo/999999/importar/").status_code == 404


@pytest.mark.panel
def test_la_direccion_de_importar_no_se_confunde_con_la_ficha_del_modulo(admin_client, mod):
    assert admin_client.get(f"/admin/cursos/modulo/{mod.pk}/change/").status_code == 200
    assert admin_client.get(url(mod)).status_code == 200
