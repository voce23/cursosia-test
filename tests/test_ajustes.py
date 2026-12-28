import pytest

from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db


def test_la_tabla_empieza_vacia_y_cargar_crea_la_fila_con_los_valores_por_defecto():
    assert AjustesSitio.objects.count() == 0
    ajustes = AjustesSitio.cargar()
    assert AjustesSitio.objects.count() == 1
    assert ajustes.nombre_sitio == "Cursosia"
    assert ajustes.lema == "Cursos en línea, a tu ritmo"
    assert "catálogo de cursos" in ajustes.texto_inicio


def test_cargar_dos_veces_no_crea_otra_fila():
    AjustesSitio.cargar()
    AjustesSitio.cargar()
    assert AjustesSitio.objects.count() == 1


def test_un_cambio_guardado_queda_en_la_base():
    ajustes = AjustesSitio.cargar()
    ajustes.lema = "Aprende a tu ritmo"
    ajustes.save()
    assert AjustesSitio.cargar().lema == "Aprende a tu ritmo"


def test_la_tabla_solo_puede_tener_una_fila():
    AjustesSitio(nombre_sitio="Uno").save()
    AjustesSitio(nombre_sitio="Dos").save()
    assert AjustesSitio.objects.count() == 1
    assert AjustesSitio.objects.get().nombre_sitio == "Dos"


def test_guardar_un_objeto_nuevo_reemplaza_la_fila_entera():
    ajustes = AjustesSitio.cargar()
    ajustes.lema = "Un lema propio"
    ajustes.save()
    AjustesSitio(nombre_sitio="Otro nombre").save()
    # el lema volvió al valor por defecto: por eso los cambios se hacen sobre cargar()
    assert AjustesSitio.cargar().lema == "Cursos en línea, a tu ritmo"


def test_el_nombre_de_la_tabla_y_el_texto_del_objeto():
    assert AjustesSitio._meta.db_table == "paginas_ajustessitio"
    assert str(AjustesSitio(nombre_sitio="Mi sitio")) == "Mi sitio"


def test_el_inicio_muestra_los_textos_guardados_en_la_base(client):
    ajustes = AjustesSitio.cargar()
    ajustes.nombre_sitio = "Academia Andina"
    ajustes.lema = "Aprende a tu ritmo"
    ajustes.texto_inicio = "Pronto abrimos las inscripciones."
    ajustes.save()
    html = client.get("/").content.decode()
    assert "<title>Academia Andina</title>" in html
    assert "<h1>Academia Andina</h1>" in html
    assert '<p class="lema">Aprende a tu ritmo</p>' in html
    assert "Pronto abrimos las inscripciones." in html


def test_el_nombre_y_el_lema_cambian_en_todas_las_paginas_y_en_el_pie(client):
    ajustes = AjustesSitio.cargar()
    ajustes.nombre_sitio = "Academia Andina"
    ajustes.lema = "Aprende a tu ritmo"
    ajustes.save()
    for direccion in ("/", "/p/acerca/"):
        html = client.get(direccion).content.decode()
        assert "Academia Andina · Aprende a tu ritmo" in html
    assert "Cursosia" not in client.get("/p/acerca/").content.decode()


def test_las_paginas_funcionan_con_la_tabla_vacia(client):
    assert AjustesSitio.objects.count() == 0
    assert client.get("/").status_code == 200
    assert AjustesSitio.objects.count() == 1
