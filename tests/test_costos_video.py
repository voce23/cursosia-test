import pytest
from django.core.management import call_command

from cursos import costos_video as c


def test_los_gigabytes_salen_de_minutos_y_megabits():
    # 120 min × 60 s × 3 Mbps = 21.600 Mb = 2.700 MB = 2,7 GB
    assert c.gigabytes(120, 3) == pytest.approx(2.7)


def test_los_minutos_vistos_son_alumnos_por_minutos_de_cada_uno():
    assert c.minutos_vistos(50, 120) == 6000


def test_cloudflare_cobra_guardar_por_miles_de_minutos_y_entregar_por_minuto_visto():
    costo = c.costo_cloudflare(120, 6000)
    assert costo.guardar == 5.0
    assert costo.entregar == 6.0
    assert costo.total == 11.0


def test_cloudflare_redondea_hacia_arriba_la_capacidad_guardada():
    assert c.costo_cloudflare(1001, 0).guardar == 10.0


def test_bunny_en_sudamerica_cuesta_mas_que_en_europa_y_norteamerica():
    sur = c.costo_bunny(120, 6000, 3, "sudamerica")
    norte = c.costo_bunny(120, 6000, 3, "europa-norteamerica")
    assert sur.entregar == pytest.approx(135 * 0.045)
    assert norte.entregar == pytest.approx(135 * 0.010)
    assert sur.total > norte.total


def test_bunny_multiplica_lo_guardado_por_las_copias():
    una = c.costo_bunny(120, 0, 3, "sudamerica", copias=1)
    tres = c.costo_bunny(120, 0, 3, "sudamerica", copias=3)
    assert tres.guardar == pytest.approx(una.guardar * 3)


def test_bunny_nunca_cobra_menos_del_minimo_mensual():
    assert c.costo_bunny(120, 0, 3, "sudamerica").total == c.BUNNY_MINIMO_MENSUAL


def test_una_region_desconocida_da_error_claro():
    with pytest.raises(ValueError, match="Región desconocida"):
        c.costo_bunny(120, 6000, 3, "luna")


def test_el_servidor_propio_necesita_subir_los_megabits_de_todos_a_la_vez():
    assert c.subida_necesaria(10, 3) == 30


def test_el_comando_muestra_todas_las_opciones(capsys):
    call_command("costo_videos", "--minutos", "120", "--alumnos", "50", "--minutos-por-alumno", "120", "--mbps", "3", "--simultaneos", "10")
    salida = capsys.readouterr().out
    assert "28 de diciembre de 2026" in salida
    assert "solo cursos gratis" in salida
    assert "= $11.00 al mes" in salida
    assert "Bunny Stream (sudamerica)" in salida
    assert "debe subir 30 Mbps" in salida
