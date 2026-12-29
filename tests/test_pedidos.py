"""La compra de un curso de pago (etapa 45): el pedido, el comprobante, el QR y lo que ve cada quien."""
import importlib
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from cursos import pagos
from cursos.models import Curso, Inscripcion, Pedido
from cursos.pagos import PagoError, crear_pedido, pedido_abierto_de, subir_comprobante
from cursos.roles import GRUPO_INSTRUCTOR
from paginas.models import AjustesSitio

pytestmark = pytest.mark.django_db

Usuario = get_user_model()
COLORES = {"color_marca": "#2a62ee", "color_fondo": "#f6f7fb"}


def entrar_como(client, usuario):
    client.force_login(usuario)
    return client


def direccion_entrar(destino):
    return f"{reverse('cuentas:entrar')}?next={destino}"


@pytest.fixture
def otra_persona(db):
    return Usuario.objects.create_user(username="beto", password="clave-de-prueba-123")


@pytest.fixture
def dueno(db):
    return Usuario.objects.create_superuser(username="duena", password="clave-de-prueba-123", email="duena@ejemplo.com")


@pytest.fixture
def instructor(db):
    usuario = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    usuario.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    return usuario


@pytest.fixture
def con_comprobante(pedido, subida_png):
    """El mismo pedido, con su comprobante ya subido (en revisión)."""
    return subir_comprobante(pedido.pk, subida_png())


@pytest.fixture
def qr_cargado(subida_png):
    ajustes = AjustesSitio.cargar()
    ajustes.qr_pago = subida_png("qr.png", 60, 60)
    ajustes.save()
    return ajustes


# --- el modelo ---


def test_la_referencia_del_pedido_lleva_su_numero_con_ceros(pedido):
    assert pedido.referencia == f"PED-{pedido.pk:06d}"


@pytest.mark.parametrize("estado,abierto", [("pendiente", True), ("en_revision", True), ("rechazado", True), ("aprobado", False)])
def test_un_pedido_aprobado_ya_no_esta_abierto(pedido, estado, abierto):
    pedido.estado = estado
    assert pedido.esta_abierto is abierto


def test_el_pedido_nuevo_espera_el_comprobante(pedido):
    assert pedido.estado == "pendiente" and not pedido.comprobante


def test_dos_pedidos_abiertos_del_mismo_curso_para_la_misma_persona_no_caben(pedido, alumno, curso_de_pago):
    with pytest.raises(IntegrityError), transaction.atomic():
        Pedido.objects.create(alumno=alumno, curso=curso_de_pago, monto=49, moneda="Bs")


@pytest.mark.parametrize("estado", ["en_revision", "rechazado"])
def test_un_pedido_en_revision_o_rechazado_tambien_cuenta_como_abierto(pedido, alumno, curso_de_pago, estado, subida_png):
    Pedido.objects.filter(pk=pedido.pk).update(estado=estado, comprobante="comprobantes/x.png")
    with pytest.raises(IntegrityError), transaction.atomic():
        Pedido.objects.create(alumno=alumno, curso=curso_de_pago, monto=49, moneda="Bs")


def test_despues_de_un_pedido_aprobado_cabe_otro_nuevo(pedido, alumno, curso_de_pago):
    Pedido.objects.filter(pk=pedido.pk).update(estado="aprobado")
    Pedido.objects.create(alumno=alumno, curso=curso_de_pago, monto=49, moneda="Bs")
    assert Pedido.objects.filter(alumno=alumno, curso=curso_de_pago).count() == 2


def test_otra_persona_puede_tener_su_propio_pedido_del_mismo_curso(pedido, otra_persona, curso_de_pago):
    Pedido.objects.create(alumno=otra_persona, curso=curso_de_pago, monto=49, moneda="Bs")
    assert Pedido.objects.filter(curso=curso_de_pago).count() == 2


def test_la_misma_persona_puede_tener_pedidos_de_cursos_distintos(pedido, alumno):
    otro = Curso.objects.create(titulo="Otro", slug="otro", resumen="x", precio=10, publicado=True)
    Pedido.objects.create(alumno=alumno, curso=otro, monto=10, moneda="Bs")
    assert alumno.pedidos.count() == 2


@pytest.mark.parametrize("monto", [0, -5])
def test_un_pedido_por_cero_o_menos_no_cabe(alumno, curso_de_pago, monto):
    with pytest.raises(IntegrityError), transaction.atomic():
        Pedido.objects.create(alumno=alumno, curso=curso_de_pago, monto=monto, moneda="Bs")


def test_un_pedido_en_revision_sin_comprobante_no_cabe(pedido):
    with pytest.raises(IntegrityError), transaction.atomic():
        Pedido.objects.filter(pk=pedido.pk).update(estado="en_revision")


def test_un_curso_con_pedidos_no_se_borra(pedido, curso_de_pago):
    with pytest.raises(ProtectedError):
        curso_de_pago.delete()


def test_una_persona_con_pedidos_no_se_borra(pedido, alumno):
    with pytest.raises(ProtectedError):
        alumno.delete()


# --- crear el pedido ---


def test_crear_un_pedido_copia_el_monto_y_la_moneda(alumno, curso_de_pago):
    ajustes = AjustesSitio.cargar()
    ajustes.moneda = "USD"
    ajustes.save()
    pedido, creado = crear_pedido(alumno, curso_de_pago)
    assert creado and pedido.monto == Decimal("49.00") and pedido.moneda == "USD" and pedido.alumno == alumno and pedido.estado == "pendiente"


def test_si_el_precio_cambia_despues_el_pedido_conserva_lo_que_se_le_dijo(alumno, curso_de_pago):
    pedido, _ = crear_pedido(alumno, curso_de_pago)
    curso_de_pago.precio = 99
    curso_de_pago.save()
    pedido.refresh_from_db()
    assert pedido.monto == Decimal("49.00")


def test_comprar_dos_veces_devuelve_el_mismo_pedido(alumno, curso_de_pago):
    primero, _ = crear_pedido(alumno, curso_de_pago)
    segundo, creado = crear_pedido(alumno, curso_de_pago)
    assert not creado and segundo.pk == primero.pk and Pedido.objects.count() == 1


def test_comprar_de_nuevo_no_intenta_crear_otro_pedido_en_la_base(pedido, alumno, curso_de_pago):
    with CaptureQueriesContext(connection) as consultas:
        crear_pedido(alumno, curso_de_pago)
    assert not [c for c in consultas if c["sql"].lstrip().upper().startswith("INSERT")]


def test_con_un_pedido_rechazado_se_sigue_con_ese_mismo(pedido, alumno, curso_de_pago):
    Pedido.objects.filter(pk=pedido.pk).update(estado="rechazado")
    otra_vez, creado = crear_pedido(alumno, curso_de_pago)
    assert not creado and otra_vez.pk == pedido.pk


def test_despues_de_uno_aprobado_comprar_crea_un_pedido_nuevo(pedido, alumno, curso_de_pago):
    Pedido.objects.filter(pk=pedido.pk).update(estado="aprobado")
    nuevo, creado = crear_pedido(alumno, curso_de_pago)
    assert creado and nuevo.pk != pedido.pk


def test_un_curso_gratis_no_se_compra(alumno, curso_publicado):
    with pytest.raises(PagoError):
        crear_pedido(alumno, curso_publicado)
    assert Pedido.objects.count() == 0


def test_si_dos_pedidos_llegan_casi_a_la_vez_gana_uno_y_el_otro_recibe_ese(pedido, alumno, curso_de_pago, monkeypatch):
    """La segunda petición no vio el pedido (aún no estaba guardado) y la base la frena: debe devolver el que ya existe, sin error."""
    llamadas = []
    real = pagos.pedido_abierto_de

    def ciega_la_primera_vez(*args):
        llamadas.append(1)
        return None if len(llamadas) == 1 else real(*args)

    monkeypatch.setattr(pagos, "pedido_abierto_de", ciega_la_primera_vez)
    devuelto, creado = crear_pedido(alumno, curso_de_pago)
    assert not creado and devuelto.pk == pedido.pk and Pedido.objects.count() == 1


def test_pedido_abierto_de_no_confunde_personas_ni_cursos(pedido, otra_persona, alumno, curso_de_pago):
    assert pedido_abierto_de(alumno, curso_de_pago) == pedido
    assert pedido_abierto_de(otra_persona, curso_de_pago) is None


# --- subir el comprobante (el servicio) ---


def test_subir_el_comprobante_deja_el_pedido_en_revision(pedido, subida_png):
    pedido = subir_comprobante(pedido.pk, subida_png())
    pedido.refresh_from_db()
    assert pedido.estado == "en_revision" and pedido.comprobante and pedido.comprobante_subido is not None
    assert pedido.comprobante.name.startswith(f"comprobantes/pedido-{pedido.pk}-")
    assert pedido.comprobante.storage.exists(pedido.comprobante.name)


def test_subir_otro_comprobante_borra_el_anterior_del_disco(con_comprobante, subida_png):
    viejo = con_comprobante.comprobante.name
    nuevo = subir_comprobante(con_comprobante.pk, subida_png("otro.png")).comprobante.name
    assert nuevo != viejo
    assert not con_comprobante.comprobante.storage.exists(viejo) and con_comprobante.comprobante.storage.exists(nuevo)


def test_subir_otro_comprobante_despues_de_un_rechazo_vuelve_a_revision_y_limpia_el_motivo(con_comprobante, subida_png):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado="rechazado", motivo_rechazo="No se ve el monto")
    pedido = subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    pedido.refresh_from_db()
    assert pedido.estado == "en_revision" and pedido.motivo_rechazo == ""


def test_subir_un_comprobante_bloquea_el_pedido_mientras_se_cambia(pedido, subida_png):
    with CaptureQueriesContext(connection) as consultas:
        subir_comprobante(pedido.pk, subida_png())
    assert any("FOR UPDATE" in c["sql"].upper() for c in consultas)


def test_si_no_se_puede_borrar_el_comprobante_viejo_el_nuevo_igual_queda_guardado(con_comprobante, subida_png, monkeypatch):
    def no_se_puede(self, nombre):
        raise PermissionError("sin permiso")

    monkeypatch.setattr(FileSystemStorage, "delete", no_se_puede)  # el almacenamiento por defecto es de este tipo
    pedido = subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    pedido.refresh_from_db()
    assert pedido.estado == "en_revision" and pedido.comprobante.storage.exists(pedido.comprobante.name)


def test_un_pedido_aprobado_no_recibe_mas_comprobantes(con_comprobante, subida_png):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado="aprobado")
    guardado = con_comprobante.comprobante.name
    with pytest.raises(PagoError):
        subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    con_comprobante.refresh_from_db()
    assert con_comprobante.comprobante.name == guardado and con_comprobante.estado == "aprobado"


def test_si_el_comprobante_viejo_ya_no_esta_en_el_disco_subir_otro_igual_funciona(con_comprobante, subida_png):
    con_comprobante.comprobante.storage.delete(con_comprobante.comprobante.name)
    pedido = subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    assert pedido.comprobante.storage.exists(pedido.comprobante.name)


# --- «Comprar» ---


def test_un_anonimo_que_pulsa_comprar_va_a_entrar_y_no_se_crea_nada(client, curso_de_pago):
    respuesta = client.post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert respuesta.status_code == 302 and respuesta["Location"] == direccion_entrar(curso_de_pago.get_absolute_url())
    assert Pedido.objects.count() == 0


def test_comprar_crea_el_pedido_y_lleva_a_su_pagina(client, alumno, curso_de_pago):
    respuesta = entrar_como(client, alumno).post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    pedido = Pedido.objects.get()
    assert respuesta.status_code == 302 and respuesta["Location"] == pedido.get_absolute_url() and pedido.alumno == alumno


def test_pulsar_comprar_dos_veces_deja_un_solo_pedido(client, alumno, curso_de_pago):
    entrar_como(client, alumno)
    for _ in range(2):
        client.post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert Pedido.objects.count() == 1


def test_comprar_con_un_enlace_normal_no_hace_nada(client, alumno, curso_de_pago):
    respuesta = entrar_como(client, alumno).get(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert respuesta.status_code == 405 and Pedido.objects.count() == 0


def test_un_curso_gratis_no_se_puede_comprar(client, alumno, curso_publicado):
    respuesta = entrar_como(client, alumno).post(reverse("cursos:comprar", args=[curso_publicado.slug]), follow=True)
    assert "no hay nada que comprar" in respuesta.content.decode() and Pedido.objects.count() == 0


def test_quien_ya_esta_inscrito_no_compra_otra_vez(client, alumno, curso_de_pago):
    Inscripcion.objects.create(alumno=alumno, curso=curso_de_pago, origen="manual")
    respuesta = entrar_como(client, alumno).post(reverse("cursos:comprar", args=[curso_de_pago.slug]), follow=True)
    assert "Ya tienes acceso" in respuesta.content.decode() and Pedido.objects.count() == 0


def test_el_dueno_no_compra_su_propio_curso(client, dueno, curso_de_pago):
    entrar_como(client, dueno).post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert Pedido.objects.count() == 0


def test_el_instructor_del_curso_no_lo_compra(client, instructor, curso_de_pago):
    curso_de_pago.instructor = instructor
    curso_de_pago.save()
    entrar_como(client, instructor).post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert Pedido.objects.count() == 0


def test_un_curso_borrador_no_se_compra(client, alumno, curso_de_pago):
    curso_de_pago.publicado = False
    curso_de_pago.save()
    respuesta = entrar_como(client, alumno).post(reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert respuesta.status_code == 404 and Pedido.objects.count() == 0


# --- la página del curso ---


def pagina_del_curso(client, curso):
    return client.get(curso.get_absolute_url()).content.decode()


def test_el_curso_de_pago_ofrece_comprar_con_su_precio_y_su_moneda(client, alumno, curso_de_pago, formulario_de):
    html = pagina_del_curso(entrar_como(client, alumno), curso_de_pago)
    formulario = formulario_de(html, reverse("cursos:comprar", args=[curso_de_pago.slug]))
    assert "csrfmiddlewaretoken" in formulario and "method=\"post\"" in formulario and "Comprar este curso · 49,00 Bs" in formulario


def test_quien_no_inicio_sesion_ve_entrar_y_no_el_boton_de_comprar(client, curso_de_pago):
    html = pagina_del_curso(client, curso_de_pago)
    assert "Inicia sesión para comprar" in html and reverse("cursos:comprar", args=[curso_de_pago.slug]) not in html


def test_con_un_pedido_abierto_el_curso_ofrece_verlo_en_lugar_de_comprar(client, pedido, alumno, curso_de_pago):
    html = pagina_del_curso(entrar_como(client, alumno), curso_de_pago)
    assert f'href="{pedido.get_absolute_url()}"' in html and "Esperando el comprobante" in html
    assert reverse("cursos:comprar", args=[curso_de_pago.slug]) not in html


def test_la_pagina_del_curso_no_muestra_el_pedido_de_otra_persona(client, pedido, otra_persona, curso_de_pago):
    html = pagina_del_curso(entrar_como(client, otra_persona), curso_de_pago)
    assert pedido.get_absolute_url() not in html and reverse("cursos:comprar", args=[curso_de_pago.slug]) in html


def test_un_curso_gratis_no_busca_pedidos_en_la_base(client, alumno, curso_publicado):
    entrar_como(client, alumno).get(curso_publicado.get_absolute_url())  # la primera visita llena cachés
    with CaptureQueriesContext(connection) as consultas:
        client.get(curso_publicado.get_absolute_url())
    assert not [c for c in consultas if "cursos_pedido" in c["sql"]]


def test_un_curso_gratis_no_ofrece_comprar(client, alumno, curso_publicado):
    assert reverse("cursos:comprar", args=[curso_publicado.slug]) not in pagina_del_curso(entrar_como(client, alumno), curso_publicado)


def test_el_precio_sale_con_la_moneda_que_eligio_el_dueno_en_el_curso_y_en_el_catalogo(client, curso_de_pago):
    ajustes = AjustesSitio.cargar()
    ajustes.moneda = "USD"
    ajustes.save()
    assert "Precio: 49,00 USD" in pagina_del_curso(client, curso_de_pago)
    assert "Precio: 49,00 USD" in client.get(reverse("cursos:catalogo")).content.decode()


# --- la página del pedido ---


def test_un_anonimo_que_abre_un_pedido_va_a_entrar(client, pedido):
    respuesta = client.get(pedido.get_absolute_url())
    assert respuesta.status_code == 302 and respuesta["Location"] == direccion_entrar(pedido.get_absolute_url())


def test_el_pedido_de_otra_persona_no_existe(client, pedido, otra_persona):
    assert entrar_como(client, otra_persona).get(pedido.get_absolute_url()).status_code == 404


def test_un_pedido_inexistente_da_404(client, alumno):
    assert entrar_como(client, alumno).get(reverse("cursos:pedido", args=[99999])).status_code == 404


def test_el_instructor_del_curso_no_ve_los_pedidos_de_sus_alumnos(client, pedido, instructor, curso_de_pago):
    curso_de_pago.instructor = instructor
    curso_de_pago.save()
    assert entrar_como(client, instructor).get(pedido.get_absolute_url()).status_code == 404


def test_el_dueno_puede_mirar_cualquier_pedido_pero_no_sube_comprobantes(client, pedido, dueno, formulario_de):
    html = entrar_como(client, dueno).get(pedido.get_absolute_url()).content.decode()
    assert pedido.referencia in html and reverse("cursos:pedido_subir", args=[pedido.pk]) not in html


def test_la_pagina_del_pedido_dice_cuanto_pagar_y_el_codigo_para_la_glosa(client, pedido, alumno):
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    assert "49,00 Bs" in html and html.count(pedido.referencia) >= 2 and "Python desde cero" in html


def test_la_pagina_del_pedido_muestra_las_instrucciones_y_los_datos_de_la_transferencia(client, pedido, alumno):
    ajustes = AjustesSitio.cargar()
    ajustes.datos_transferencia = "Banco Andino\nCuenta 123-456\nTitular: Ana Pérez"
    ajustes.instrucciones_pago = "Paga y avisa."
    ajustes.save()
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    assert "Paga y avisa." in html and "Banco Andino" in html and "Cuenta 123-456" in html and "<br>" in html


def test_los_datos_de_pago_escritos_con_html_no_se_ejecutan(client, pedido, alumno):
    ajustes = AjustesSitio.cargar()
    ajustes.datos_transferencia = "<script>alert(1)</script>"
    ajustes.instrucciones_pago = "<img src=x onerror=alert(2)>"
    ajustes.save()
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    assert "<script>alert(1)" not in html and "<img src=x" not in html and "&lt;script&gt;" in html


def test_con_qr_cargado_la_pagina_lo_muestra_por_la_direccion_protegida(client, pedido, alumno, qr_cargado):
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    assert f'src="{reverse("cursos:pedido_qr", args=[pedido.pk])}"' in html and "Código QR para pagar 49,00 Bs" in html


def test_sin_qr_la_pagina_no_pone_una_imagen_rota(client, pedido, alumno):
    ajustes = AjustesSitio.cargar()
    ajustes.datos_transferencia = "Banco Andino"
    ajustes.save()
    assert "pedido-qr" not in entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()


def test_sin_qr_ni_datos_la_pagina_avisa_que_hay_que_escribir(client, pedido, alumno):
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    assert "Todavía no están cargados los datos de pago" in html and reverse("paginas:contacto") in html


def test_la_pagina_del_pedido_no_se_indexa_ni_se_guarda_en_cache_compartida(client, pedido, alumno):
    respuesta = entrar_como(client, alumno).get(pedido.get_absolute_url())
    assert respuesta["X-Robots-Tag"] == "noindex, nofollow" and "private" in respuesta["Cache-Control"]
    assert 'name="robots" content="noindex' in respuesta.content.decode() and 'rel="canonical"' not in respuesta.content.decode()


@pytest.mark.parametrize(
    "estado,frase",
    [
        ("pendiente", "Todavía no tienes acceso al curso"),
        ("en_revision", "lo estamos revisando"),
        ("rechazado", "No pudimos aprobar tu comprobante"),
        ("aprobado", "Tu pago fue aprobado"),
    ],
)
def test_la_pagina_explica_en_que_estado_va_el_pedido(client, con_comprobante, alumno, estado, frase):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado=estado)
    assert frase in entrar_como(client, alumno).get(con_comprobante.get_absolute_url()).content.decode()


def test_un_pedido_rechazado_muestra_el_motivo_que_escribio_el_dueno(client, con_comprobante, alumno):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado="rechazado", motivo_rechazo="No se ve el monto <b>exacto</b>")
    html = entrar_como(client, alumno).get(con_comprobante.get_absolute_url()).content.decode()
    assert "No se ve el monto &lt;b&gt;exacto&lt;/b&gt;" in html


def test_un_pedido_aprobado_ya_no_pide_pagar_ni_subir(client, con_comprobante, alumno, qr_cargado):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado="aprobado")
    html = entrar_como(client, alumno).get(con_comprobante.get_absolute_url()).content.decode()
    assert "Cómo pagar" not in html and reverse("cursos:pedido_subir", args=[con_comprobante.pk]) not in html and "Ir al curso" in html


def test_el_formulario_del_comprobante_sube_archivos_y_lleva_su_token(client, pedido, alumno, formulario_de):
    html = entrar_como(client, alumno).get(pedido.get_absolute_url()).content.decode()
    formulario = formulario_de(html, reverse("cursos:pedido_subir", args=[pedido.pk]))
    assert 'enctype="multipart/form-data"' in formulario and "csrfmiddlewaretoken" in formulario and 'type="file"' in formulario


def test_con_un_comprobante_subido_la_pagina_ofrece_verlo_y_subir_otro(client, con_comprobante, alumno):
    html = entrar_como(client, alumno).get(con_comprobante.get_absolute_url()).content.decode()
    assert reverse("cursos:pedido_comprobante", args=[con_comprobante.pk]) in html and "Subir otro comprobante" in html


# --- subir el comprobante (la página) ---


def subir(client, pedido, archivo):
    return client.post(reverse("cursos:pedido_subir", args=[pedido.pk]), {"comprobante": archivo})


def test_subir_un_comprobante_valido_deja_el_pedido_en_revision_y_vuelve_a_su_pagina(client, pedido, alumno, subida_png):
    respuesta = subir(entrar_como(client, alumno), pedido, subida_png())
    pedido.refresh_from_db()
    assert respuesta.status_code == 302 and respuesta["Location"] == pedido.get_absolute_url() and pedido.estado == "en_revision"


def test_al_subir_el_comprobante_la_persona_recibe_un_aviso(client, pedido, alumno, subida_png):
    respuesta = entrar_como(client, alumno).post(reverse("cursos:pedido_subir", args=[pedido.pk]), {"comprobante": subida_png()}, follow=True)
    assert "Recibimos tu comprobante" in respuesta.content.decode()


def test_subir_un_pdf_tambien_sirve(client, pedido, alumno, subida_pdf):
    subir(entrar_como(client, alumno), pedido, subida_pdf())
    pedido.refresh_from_db()
    assert pedido.estado == "en_revision" and pedido.comprobante.name.endswith(".pdf")


def test_un_archivo_que_no_es_comprobante_se_rechaza_y_el_pedido_no_cambia(client, pedido, alumno):
    respuesta = subir(entrar_como(client, alumno), pedido, SimpleUploadedFile("pago.png", b"no soy una imagen"))
    pedido.refresh_from_db()
    assert respuesta.status_code == 400 and "no es una imagen válida" in respuesta.content.decode()
    assert pedido.estado == "pendiente" and not pedido.comprobante


def test_enviar_el_formulario_sin_archivo_pide_elegir_uno(client, pedido, alumno):
    respuesta = entrar_como(client, alumno).post(reverse("cursos:pedido_subir", args=[pedido.pk]), {})
    assert respuesta.status_code == 400 and "Elige la foto o el PDF" in respuesta.content.decode()


def test_un_archivo_vacio_se_rechaza(client, pedido, alumno):
    respuesta = subir(entrar_como(client, alumno), pedido, SimpleUploadedFile("pago.png", b""))
    assert respuesta.status_code == 400 and "El archivo está vacío" in respuesta.content.decode()


def test_un_archivo_muy_pesado_se_rechaza_con_el_aviso_de_la_aplicacion(client, pedido, alumno, subida_pdf):
    respuesta = subir(entrar_como(client, alumno), pedido, subida_pdf(relleno=5 * 1024 * 1024))
    assert respuesta.status_code == 400 and "el máximo son 5 MB" in respuesta.content.decode()


def test_el_comprobante_con_nombre_de_ruta_se_guarda_con_nombre_generado(client, pedido, alumno, subida_png):
    subir(entrar_como(client, alumno), pedido, subida_png("../../../etc/passwd.png"))
    pedido.refresh_from_db()
    assert ".." not in pedido.comprobante.name and pedido.comprobante.name.startswith("comprobantes/pedido-")


def test_nadie_mas_puede_subir_el_comprobante_de_otra_persona(client, pedido, otra_persona, subida_png):
    respuesta = subir(entrar_como(client, otra_persona), pedido, subida_png())
    pedido.refresh_from_db()
    assert respuesta.status_code == 404 and pedido.estado == "pendiente"


def test_ni_el_dueno_sube_el_comprobante_de_otra_persona(client, pedido, dueno, subida_png):
    respuesta = subir(entrar_como(client, dueno), pedido, subida_png())
    pedido.refresh_from_db()
    assert respuesta.status_code == 404 and pedido.estado == "pendiente"


def test_un_anonimo_no_sube_comprobantes(client, pedido, subida_png):
    respuesta = subir(client, pedido, subida_png())
    pedido.refresh_from_db()
    assert respuesta.status_code == 302 and "entrar" in respuesta["Location"] and pedido.estado == "pendiente"


def test_subir_con_un_enlace_normal_no_hace_nada(client, pedido, alumno):
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_subir", args=[pedido.pk])).status_code == 405


def test_en_un_pedido_aprobado_subir_otro_comprobante_muestra_un_aviso_y_no_cambia_nada(client, con_comprobante, alumno, subida_png):
    Pedido.objects.filter(pk=con_comprobante.pk).update(estado="aprobado")
    guardado = con_comprobante.comprobante.name
    respuesta = entrar_como(client, alumno).post(reverse("cursos:pedido_subir", args=[con_comprobante.pk]), {"comprobante": subida_png("otro.png")}, follow=True)
    con_comprobante.refresh_from_db()
    assert "ya está aprobado" in respuesta.content.decode() and con_comprobante.comprobante.name == guardado


# --- abrir el comprobante ---


def test_el_alumno_abre_su_comprobante_y_la_foto_se_ve_en_el_navegador(client, con_comprobante, alumno):
    respuesta = entrar_como(client, alumno).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk]))
    contenido = b"".join(respuesta.streaming_content)
    assert respuesta.status_code == 200 and respuesta["Content-Type"] == "image/png" and contenido.startswith(b"\x89PNG")
    assert respuesta["Content-Disposition"].startswith("inline") and con_comprobante.referencia in respuesta["Content-Disposition"]


def test_un_pdf_se_descarga_en_lugar_de_abrirse(client, pedido, alumno, subida_pdf):
    subir_comprobante(pedido.pk, subida_pdf())
    respuesta = entrar_como(client, alumno).get(reverse("cursos:pedido_comprobante", args=[pedido.pk]))
    assert respuesta["Content-Type"] == "application/pdf" and respuesta["Content-Disposition"].startswith("attachment")


def test_el_dueno_abre_el_comprobante_de_un_alumno(client, con_comprobante, dueno):
    assert entrar_como(client, dueno).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk])).status_code == 200


def test_otra_persona_no_abre_el_comprobante(client, con_comprobante, otra_persona):
    assert entrar_como(client, otra_persona).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk])).status_code == 404


def test_el_instructor_no_abre_el_comprobante_de_sus_alumnos(client, con_comprobante, instructor, curso_de_pago):
    curso_de_pago.instructor = instructor
    curso_de_pago.save()
    assert entrar_como(client, instructor).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk])).status_code == 404


def test_un_anonimo_no_abre_el_comprobante(client, con_comprobante):
    respuesta = client.get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk]))
    assert respuesta.status_code == 302 and "entrar" in respuesta["Location"]


def test_un_pedido_sin_comprobante_da_404(client, pedido, alumno):
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_comprobante", args=[pedido.pk])).status_code == 404


def test_si_el_archivo_ya_no_esta_en_el_disco_da_404_y_no_un_error(client, con_comprobante, alumno):
    con_comprobante.comprobante.storage.delete(con_comprobante.comprobante.name)
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk])).status_code == 404


def test_el_comprobante_no_se_guarda_en_caches_compartidas(client, con_comprobante, alumno):
    assert "private" in entrar_como(client, alumno).get(reverse("cursos:pedido_comprobante", args=[con_comprobante.pk]))["Cache-Control"]


def test_el_comprobante_no_se_puede_abrir_por_su_ruta_en_media(client, con_comprobante, alumno):
    assert entrar_como(client, alumno).get(f"/media/{con_comprobante.comprobante.name}").status_code == 404


# --- el QR ---


def test_el_alumno_ve_el_qr_dentro_de_su_pedido(client, pedido, alumno, qr_cargado):
    respuesta = entrar_como(client, alumno).get(reverse("cursos:pedido_qr", args=[pedido.pk]))
    assert respuesta.status_code == 200 and respuesta["Content-Type"] == "image/png" and b"".join(respuesta.streaming_content).startswith(b"\x89PNG")


def test_otra_persona_no_ve_el_qr_por_un_pedido_ajeno(client, pedido, otra_persona, qr_cargado):
    assert entrar_como(client, otra_persona).get(reverse("cursos:pedido_qr", args=[pedido.pk])).status_code == 404


def test_un_anonimo_no_ve_el_qr(client, pedido, qr_cargado):
    respuesta = client.get(reverse("cursos:pedido_qr", args=[pedido.pk]))
    assert respuesta.status_code == 302 and "entrar" in respuesta["Location"]


def test_sin_qr_cargado_la_direccion_da_404(client, pedido, alumno):
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_qr", args=[pedido.pk])).status_code == 404


def test_un_pedido_aprobado_ya_no_muestra_el_qr(client, pedido, alumno, qr_cargado):
    Pedido.objects.filter(pk=pedido.pk).update(estado="aprobado")
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_qr", args=[pedido.pk])).status_code == 404


def test_el_qr_no_se_puede_abrir_por_su_ruta_en_media(client, alumno, qr_cargado):
    assert entrar_como(client, alumno).get(f"/media/{qr_cargado.qr_pago.name}").status_code == 404


def test_si_el_archivo_del_qr_ya_no_esta_da_404(client, pedido, alumno, qr_cargado):
    qr_cargado.qr_pago.storage.delete(qr_cargado.qr_pago.name)
    assert entrar_como(client, alumno).get(reverse("cursos:pedido_qr", args=[pedido.pk])).status_code == 404


# --- «Mi cuenta» y los buscadores ---


def test_mi_cuenta_lista_mis_pedidos_con_su_estado(client, pedido, alumno):
    html = entrar_como(client, alumno).get(reverse("cuentas:mi_cuenta")).content.decode()
    assert "Mis pedidos" in html and f'href="{pedido.get_absolute_url()}"' in html and "Esperando el comprobante" in html


def test_mi_cuenta_no_lista_los_pedidos_de_otras_personas(client, pedido, otra_persona):
    assert "Mis pedidos" not in entrar_como(client, otra_persona).get(reverse("cuentas:mi_cuenta")).content.decode()


def test_robots_pide_no_recorrer_los_pedidos_ni_el_boton_de_comprar(client):
    lineas = client.get("/robots.txt").content.decode().splitlines()
    assert "Disallow: /pedidos/" in lineas and "Disallow: /cursos/*/comprar/" in lineas


# --- el panel del dueño ---


def test_el_dueno_ve_los_pedidos_en_el_panel(admin_client, pedido):
    html = admin_client.get(reverse("admin:cursos_pedido_changelist")).content.decode()
    assert pedido.referencia in html and "49,00 Bs" in html and "Esperando el comprobante" in html


def test_la_ficha_del_pedido_enlaza_al_comprobante_protegido(admin_client, con_comprobante):
    html = admin_client.get(reverse("admin:cursos_pedido_change", args=[con_comprobante.pk])).content.decode()
    assert f'href="{reverse("cursos:pedido_comprobante", args=[con_comprobante.pk])}"' in html and "/media/" not in html


def test_la_ficha_sin_comprobante_lo_dice(admin_client, pedido):
    assert "Todavía no subió comprobante" in admin_client.get(reverse("admin:cursos_pedido_change", args=[pedido.pk])).content.decode()


def test_en_el_panel_no_se_agregan_pedidos_a_mano(admin_client):
    assert admin_client.get(reverse("admin:cursos_pedido_add")).status_code == 403


def test_en_el_panel_los_datos_del_pedido_no_se_editan(admin_client, pedido):
    respuesta = admin_client.post(reverse("admin:cursos_pedido_change", args=[pedido.pk]), {"estado": "aprobado"})
    pedido.refresh_from_db()
    assert respuesta.status_code == 403 and pedido.estado == "pendiente"


def test_el_instructor_no_ve_los_pedidos_en_el_panel(client, instructor, pedido):
    respuesta = entrar_como(client, instructor).get(reverse("admin:cursos_pedido_changelist"))
    assert respuesta.status_code == 403


def test_la_lista_de_pedidos_gasta_las_mismas_consultas_con_uno_que_con_muchos(admin_client, pedido, curso_de_pago):
    admin_client.get(reverse("admin:cursos_pedido_changelist"))
    with CaptureQueriesContext(connection) as pocas:
        admin_client.get(reverse("admin:cursos_pedido_changelist"))
    for numero in range(8):
        persona = Usuario.objects.create_user(username=f"persona{numero}", password="clave-de-prueba-123")
        Pedido.objects.create(alumno=persona, curso=curso_de_pago, monto=49, moneda="Bs")
    with CaptureQueriesContext(connection) as muchas:
        admin_client.get(reverse("admin:cursos_pedido_changelist"))
    assert len(muchas) == len(pocas)


# --- los ajustes de cobro en el panel ---

FICHA = "/admin/paginas/ajustessitio/1/change/"


def datos_de_ajustes(**cambios):
    return {"nombre_sitio": "Cursosia", "lema": "x", "texto_inicio": "y", "moneda": "Bs", **COLORES, **cambios}


def test_el_dueno_cambia_la_moneda_y_los_datos_de_cobro_desde_el_panel(admin_client):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(moneda="USD", datos_transferencia="Banco Andino", instrucciones_pago="Paga ya."))
    ajustes = AjustesSitio.cargar()
    assert respuesta.status_code == 302 and (ajustes.moneda, ajustes.datos_transferencia, ajustes.instrucciones_pago) == ("USD", "Banco Andino", "Paga ya.")


def test_el_dueno_sube_el_qr_desde_el_panel(admin_client, subida_png):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(qr_pago=subida_png("mi-qr.png", 50, 50)))
    ajustes = AjustesSitio.cargar()
    assert respuesta.status_code == 302 and ajustes.qr_pago.name.startswith("sitio/qr-pago-") and "mi-qr" not in ajustes.qr_pago.name


def test_el_panel_rechaza_un_qr_que_no_es_imagen(admin_client):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(qr_pago=SimpleUploadedFile("qr.png", b"no soy una imagen")))
    assert respuesta.status_code == 200 and not AjustesSitio.cargar().qr_pago


def test_el_panel_rechaza_un_qr_demasiado_grande_en_pixeles(admin_client, subida_png):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(qr_pago=subida_png("qr.png", 3001, 1)))
    assert respuesta.status_code == 200 and "mide 3001" in respuesta.content.decode() and not AjustesSitio.cargar().qr_pago


def test_el_panel_rechaza_un_qr_con_la_extension_equivocada(admin_client, subida_png):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(qr_pago=subida_png("qr.png", formato="JPEG")))
    assert respuesta.status_code == 200 and "por dentro es JPEG" in respuesta.content.decode() and not AjustesSitio.cargar().qr_pago


def test_la_ficha_de_ajustes_no_enlaza_al_qr_en_media(admin_client, qr_cargado):
    html = admin_client.get(FICHA).content.decode()
    assert "/media/" not in html and "(privado)" in html and "Cobro: QR y transferencia" in html


def test_la_moneda_no_puede_quedar_vacia(admin_client):
    AjustesSitio.cargar()
    respuesta = admin_client.post(FICHA, datos_de_ajustes(moneda=""))
    assert respuesta.status_code == 200 and AjustesSitio.cargar().moneda == "Bs"


# --- la migración que renueva el aviso ---


def correr_renovar_aviso():
    modulo = importlib.import_module("paginas.migrations.0009_cobro")
    modulo.renovar_aviso(apps, None)
    return modulo


def test_la_migracion_cambia_el_aviso_viejo_por_el_nuevo():
    modulo = importlib.import_module("paginas.migrations.0009_cobro")
    AjustesSitio.cargar()
    AjustesSitio.objects.update(aviso_curso_de_pago=modulo.AVISO_ANTERIOR)
    correr_renovar_aviso()
    assert AjustesSitio.cargar().aviso_curso_de_pago == modulo.AVISO_NUEVO


def test_la_migracion_no_toca_un_aviso_que_el_dueno_ya_escribio():
    AjustesSitio.cargar()
    AjustesSitio.objects.update(aviso_curso_de_pago="Mi propio aviso.")
    correr_renovar_aviso()
    assert AjustesSitio.cargar().aviso_curso_de_pago == "Mi propio aviso."


def test_el_aviso_nuevo_de_la_migracion_es_el_que_traen_los_ajustes_nuevos():
    modulo = importlib.import_module("paginas.migrations.0009_cobro")
    assert modulo.AVISO_NUEVO == AjustesSitio._meta.get_field("aviso_curso_de_pago").default
