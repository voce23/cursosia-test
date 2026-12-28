from django.db import migrations

# sin el nombre del sitio: antes salía de los ajustes; ahora es texto editable y no debe quedar con un nombre viejo si el dueño lo cambia
ACERCA = "Esta es una plataforma de cursos en línea: cada lección tiene su video, su texto y su guía para descargar."


def sembrar(apps, schema_editor):
    """El sitio sigue igual que antes de que el menú y «Acerca de» se pudieran editar: se crean con lo que ya decían las plantillas.

    Solo si no hay nada: si el dueño ya armó su menú, no se le toca.
    """
    Pagina, ItemMenu = apps.get_model("paginas", "Pagina"), apps.get_model("paginas", "ItemMenu")
    if ItemMenu.objects.exists():
        return
    acerca, _ = Pagina.objects.get_or_create(slug="acerca", defaults={"titulo": "Acerca de", "contenido": ACERCA, "publicada": True})
    ItemMenu.objects.bulk_create([
        ItemMenu(etiqueta="Inicio", destino="inicio", orden=1),
        ItemMenu(etiqueta="Cursos", destino="cursos", orden=2),
        ItemMenu(etiqueta="Acerca de", destino="pagina", pagina=acerca, orden=3),
        ItemMenu(etiqueta="Contacto", destino="contacto", orden=4),
    ])


class Migration(migrations.Migration):

    dependencies = [
        ("paginas", "0004_contenido_editable"),
    ]

    operations = [
        migrations.RunPython(sembrar, migrations.RunPython.noop),
    ]
