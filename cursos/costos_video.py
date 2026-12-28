"""Cuánto cuesta alojar los videos: las cuentas, con los precios publicados.

Los precios salen de las páginas oficiales de cada servicio, consultadas el 28 de
diciembre de 2026. Cambian: antes de decidir, compruébalos en la página del servicio.
Los dólares son los de esas páginas (solo dicen «$»).
"""
from math import ceil
from typing import NamedTuple

CONSULTADO = "28 de diciembre de 2026"

# Cloudflare Stream: se paga por minutos guardados y por minutos entregados.
CLOUDFLARE_GUARDAR_POR_1000_MIN = 5.0  # al mes, por cada 1.000 minutos de capacidad
CLOUDFLARE_ENTREGAR_POR_1000_MIN = 1.0  # por cada 1.000 minutos vistos

# Bunny Stream: se paga por gigabytes guardados y por gigabytes entregados.
BUNNY_GUARDAR_POR_GB = 0.01  # región Frankfurt
BUNNY_ENTREGAR_POR_GB = {
    "europa-norteamerica": 0.010,
    "sudamerica": 0.045,
    "asia-oceania": 0.030,
    "oriente-medio-africa": 0.060,
}
BUNNY_MINIMO_MENSUAL = 1.0


class Costo(NamedTuple):
    guardar: float
    entregar: float
    total: float


def minutos_vistos(alumnos, minutos_por_alumno):
    """Los minutos que se entregan en el mes: cada alumno ve su parte."""
    return alumnos * minutos_por_alumno


def gigabytes(minutos, mbps):
    """Gigabytes de un video: minutos × 60 segundos × megabits por segundo ÷ 8 ÷ 1.000.

    Supone 1 GB = 1.000 MB. Los servicios pueden contar distinto; la diferencia es chica.
    """
    return minutos * 60 * mbps / 8 / 1000


def costo_cloudflare(minutos_guardados, minutos_entregados):
    guardar = ceil(minutos_guardados / 1000) * CLOUDFLARE_GUARDAR_POR_1000_MIN
    entregar = minutos_entregados / 1000 * CLOUDFLARE_ENTREGAR_POR_1000_MIN
    return Costo(guardar, entregar, guardar + entregar)


def costo_bunny(minutos_guardados, minutos_entregados, mbps, region, copias=1):
    """`copias`: cuántas veces se guarda el video (cada calidad que se codifica cuenta aparte)."""
    if region not in BUNNY_ENTREGAR_POR_GB:
        raise ValueError(f"Región desconocida: {region}. Opciones: {', '.join(BUNNY_ENTREGAR_POR_GB)}")
    guardar = gigabytes(minutos_guardados, mbps) * copias * BUNNY_GUARDAR_POR_GB
    entregar = gigabytes(minutos_entregados, mbps) * BUNNY_ENTREGAR_POR_GB[region]
    return Costo(guardar, entregar, max(guardar + entregar, BUNNY_MINIMO_MENSUAL))


def subida_necesaria(espectadores_a_la_vez, mbps):
    """Servidor propio: megabits por segundo que tu internet debe SUBIR si todos miran a la vez."""
    return espectadores_a_la_vez * mbps
