"""El progreso de una persona en un curso: cuántas lecciones lleva y cuál sigue (docs/INSCRIPCION.md)."""


def resumen(curso, hechas):
    """Las cuentas del curso para quien lo mira. `hechas` es el conjunto de ids de las lecciones que ya completó.

    El curso debe traer sus módulos y lecciones ya cargados (`prefetch_related("modulos__lecciones")`): así no gasta consultas.
    """
    lecciones = [una for modulo in curso.modulos.all() for una in modulo.lecciones.all()]
    total = len(lecciones)
    hechas_aqui = sum(1 for una in lecciones if una.pk in hechas)  # solo cuentan las lecciones que el curso tiene hoy
    pendiente = next((una for una in lecciones if una.pk not in hechas), None)
    return {
        "total": total,
        "hechas": hechas_aqui,
        "porcentaje": round(100 * hechas_aqui / total) if total else 0,
        "terminado": total > 0 and pendiente is None,
        "siguiente": pendiente or (lecciones[0] if lecciones else None),  # la primera pendiente; si terminó, volver al principio
    }
