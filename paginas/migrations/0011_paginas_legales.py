from django.db import migrations

from paginas.legales import PAGINAS


def sembrar(apps, schema_editor):
    """Crea los borradores de las páginas legales (términos, privacidad, cookies, reembolsos y aviso legal).

    Sin publicar y para el pie de página. Si el dueño ya tiene una página con esa dirección corta, NO se toca. Los textos salen de
    `paginas/legales.py` (docs/LEGAL.md): son un punto de partida, no consejo legal.
    """
    Pagina = apps.get_model("paginas", "Pagina")
    for slug, titulo, contenido in PAGINAS:
        Pagina.objects.get_or_create(slug=slug, defaults={"titulo": titulo, "contenido": contenido, "publicada": False, "en_pie": True})


class Migration(migrations.Migration):

    dependencies = [
        ("paginas", "0010_correos"),
    ]

    operations = [
        migrations.RunPython(sembrar, migrations.RunPython.noop),
    ]
