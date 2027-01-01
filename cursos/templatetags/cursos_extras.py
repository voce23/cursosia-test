from django import template

register = template.Library()


@register.filter
def duracion(minutos):
    """Minutos dichos para una persona: «45 min», «2 h», «1 h 20 min». Vacío si no hay minutos (no se escribe «0 min»)."""
    try:
        minutos = int(minutos)
    except (TypeError, ValueError):
        return ""
    if minutos <= 0:
        return ""
    horas, resto = divmod(minutos, 60)
    if not horas:
        return f"{resto} min"
    return f"{horas} h" if not resto else f"{horas} h {resto} min"
