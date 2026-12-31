"""«Estado del sitio» del panel (config/estado.py y config/panel.py, etapa 55): lo que necesita atención y la lista de «antes de abrir al público».

Solo el dueño la ve, y nunca muestra el valor de un ajuste: solo «listo» o «falta».
"""
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.utils import timezone

from config import estado
from cuentas.models import Intento
from cursos import pagos
from cursos.models import Inscripcion, Pedido
from cursos.roles import GRUPO_INSTRUCTOR
from paginas.legales import PAGINAS
from paginas.models import AjustesSitio, CorreoSaliente, MensajeContacto, Pagina

pytestmark = pytest.mark.django_db
CLAVE = "clave-de-prueba-123"
URL = "/admin/estado/"


@pytest.fixture
def dueno_en_sesion(client):
    client.force_login(get_user_model().objects.create_superuser(username="dueno", email="d@example.com", password=CLAVE))
    return client


def pagina(dueno):
    return dueno.get(URL).content.decode()


def item(lista, empieza):
    return next(i for i in lista["items"] if i["texto"].startswith(empieza))


# --- quién entra ---


def test_un_anonimo_va_a_entrar(client):
    respuesta = client.get(URL)
    assert respuesta.status_code == 302 and respuesta.url.startswith("/admin/login/")


def test_un_alumno_sin_permiso_de_equipo_no_entra(alumno_en_sesion):
    assert alumno_en_sesion.get(URL).status_code == 302


def test_un_instructor_recibe_403(client):
    instructor = get_user_model().objects.create_user(username="profe", password=CLAVE, is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    client.force_login(instructor)
    assert client.get(URL).status_code == 403


def test_el_dueno_entra(dueno_en_sesion):
    respuesta = dueno_en_sesion.get(URL)
    assert respuesta.status_code == 200 and "Estado del sitio" in respuesta.content.decode()


def test_la_portada_del_dueno_trae_el_resumen_con_el_enlace(dueno_en_sesion):
    html = dueno_en_sesion.get("/admin/").content.decode()
    assert 'id="resumen-estado"' in html and 'href="/admin/estado/"' in html


def test_la_portada_del_instructor_no_trae_el_resumen(client):
    instructor = get_user_model().objects.create_user(username="profe", password=CLAVE, is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    client.force_login(instructor)
    html = client.get("/admin/").content.decode()
    assert 'id="resumen-estado"' not in html and "/admin/estado/" not in html


# --- lo que necesita atención ---


def fila(titulo_empieza):
    return next(f for f in estado.pendientes()["cola"] if f["titulo"].startswith(titulo_empieza))


def test_sin_nada_pendiente_todo_esta_en_cero():
    cola = estado.pendientes()["cola"]
    assert [f["cantidad"] for f in cola] == [0, 0, 0, 0] and not any(f["atencion"] for f in cola)
    assert fila("Comprobantes")["detalle"] == "Ninguno esperando."


def test_un_comprobante_en_revision_se_cuenta_y_dice_hace_cuanto(pedido, subida_png):
    pagos.subir_comprobante(pedido.pk, subida_png())
    f = fila("Comprobantes")
    assert f["cantidad"] == 1 and f["atencion"] is True and f["urgente"] is False
    assert f["detalle"] == "El más antiguo se subió hace 1 min." and f["enlace"].endswith("?estado__exact=en_revision")


def test_con_mas_de_24_horas_esperando_se_marca_urgente(pedido, subida_png):
    pagos.subir_comprobante(pedido.pk, subida_png())
    Pedido.objects.update(comprobante_subido=timezone.now() - timedelta(hours=25))
    f = fila("Comprobantes")
    assert f["urgente"] is True and "hace 1 día" in f["detalle"]


def test_la_pagina_dice_que_lleva_mas_de_24_horas_solo_cuando_es_cierto(dueno_en_sesion, pedido, subida_png):
    pagos.subir_comprobante(pedido.pk, subida_png())
    assert "lleva más de 24 horas" not in pagina(dueno_en_sesion) and "· atender" in pagina(dueno_en_sesion)
    Pedido.objects.update(comprobante_subido=timezone.now() - timedelta(hours=25))
    assert "lleva más de 24 horas" in pagina(dueno_en_sesion)


def test_con_menos_de_24_horas_todavia_no_es_urgente(pedido, subida_png):
    pagos.subir_comprobante(pedido.pk, subida_png())
    Pedido.objects.update(comprobante_subido=timezone.now() - timedelta(hours=23))
    assert fila("Comprobantes")["urgente"] is False


def test_un_pedido_que_espera_su_comprobante_no_cuenta_como_por_revisar(pedido):
    assert fila("Comprobantes")["cantidad"] == 0 and fila("Pedidos esperando")["cantidad"] == 1
    assert fila("Pedidos esperando")["atencion"] is False


def test_el_mas_viejo_es_el_primero_en_subirse(pedido, subida_png, curso_con_modulos):
    otro = get_user_model().objects.create_user(username="beto", password=CLAVE)
    segundo = Pedido.objects.create(alumno=otro, curso=pedido.curso, monto=49, moneda="Bs")
    pagos.subir_comprobante(pedido.pk, subida_png())
    pagos.subir_comprobante(segundo.pk, subida_png())
    Pedido.objects.filter(pk=pedido.pk).update(comprobante_subido=timezone.now() - timedelta(hours=5))
    f = fila("Comprobantes")
    assert f["cantidad"] == 2 and "hace 5 horas" in f["detalle"]


def test_los_correos_fallidos_se_cuentan_con_su_ultimo_error():
    CorreoSaliente.objects.create(destinatario="a@example.com", asunto="x", cuerpo="y", tipo="contacto", estado="fallido", error="se cayó el servidor")
    CorreoSaliente.objects.create(destinatario="b@example.com", asunto="x", cuerpo="y", tipo="contacto", estado="enviado")
    f = fila("Correos")
    assert f["cantidad"] == 1 and f["atencion"] is True and f["detalle"] == "Último error: se cayó el servidor"


def test_un_correo_fallido_sin_texto_de_error_igual_cuenta():
    CorreoSaliente.objects.create(destinatario="a@example.com", asunto="x", cuerpo="y", tipo="contacto", estado="fallido")
    f = fila("Correos")
    assert f["cantidad"] == 1 and f["detalle"] == "Último error: sin detalle"


def test_los_mensajes_sin_leer(db):
    for leido in (False, False, True):
        MensajeContacto.objects.create(nombre="Ana", correo="a@example.com", mensaje="Hola, quisiera saber más", leido=leido)
    f = fila("Mensajes")
    assert f["cantidad"] == 2 and f["atencion"] is True and f["enlace"].endswith("?leido__exact=0")


def test_los_intentos_de_las_ultimas_24_horas_por_accion():
    for _ in range(3):
        Intento.objects.create(accion="entrar", ip="203.0.113.1")
    Intento.objects.create(accion="contacto", ip="203.0.113.1")
    viejo = Intento.objects.create(accion="entrar", ip="203.0.113.1")
    Intento.objects.filter(pk=viejo.pk).update(creado=timezone.now() - timedelta(hours=25))
    assert dict(estado.pendientes()["intentos"]) == {"Entrar (contraseña equivocada)": 3, "Enviar un mensaje de contacto": 1}


def test_el_movimiento_cuenta_lo_reciente(alumno, curso_publicado):
    viejo = get_user_model().objects.create_user(username="viejo", password=CLAVE)
    get_user_model().objects.filter(pk=viejo.pk).update(date_joined=timezone.now() - timedelta(days=8))
    Inscripcion.objects.create(alumno=alumno, curso=curso_publicado, origen="manual")
    vieja = Inscripcion.objects.create(alumno=viejo, curso=curso_publicado, origen="manual")
    Inscripcion.objects.filter(pk=vieja.pk).update(creada=timezone.now() - timedelta(days=10))
    movimiento = {f["titulo"]: f["cantidad"] for f in estado.pendientes()["movimiento"]}
    assert movimiento == {"Cuentas creadas en los últimos 7 días": 1, "Inscripciones en los últimos 7 días": 1, "Cursos publicados": 1}


def test_el_resumen_de_la_portada_lleva_los_tres_numeros_y_lo_que_falta(pedido, subida_png):
    pagos.subir_comprobante(pedido.pk, subida_png())
    MensajeContacto.objects.create(nombre="Ana", correo="a@example.com", mensaje="Hola, quisiera saber más")
    resumen = estado.resumen_corto()
    assert (resumen["en_revision"], resumen["correos_fallidos"], resumen["sin_leer"]) == (1, 0, 1) and resumen["faltan"] > 0


def test_el_resumen_de_la_portada_cuenta_solo_los_correos_que_fallaron():
    for estado_del_correo in ("fallido", "enviado", "enviado", "pendiente"):
        CorreoSaliente.objects.create(destinatario="a@example.com", asunto="x", cuerpo="y", tipo="contacto", estado=estado_del_correo)
    assert estado.resumen_corto()["correos_fallidos"] == 1


def test_la_portada_del_dueno_muestra_los_correos_que_fallaron(dueno_en_sesion):
    CorreoSaliente.objects.create(destinatario="a@example.com", asunto="x", cuerpo="y", tipo="contacto", estado="fallido", error="se cayó")
    html = dueno_en_sesion.get("/admin/").content.decode()
    assert "Correos que fallaron</th><td>1</td>" in html


@pytest.mark.parametrize("segundos, dicho", [(0, "hace 1 min"), (59, "hace 1 min"), (120, "hace 2 min"), (3599, "hace 59 min"), (3600, "hace 1 hora"), (7200, "hace 2 horas"),
                                              (86399, "hace 23 horas"), (86400, "hace 1 día"), (172800, "hace 2 días")])
def test_hace_cuanto(segundos, dicho):
    assert estado._hace(timezone.now() - timedelta(seconds=segundos)) == dicho


# --- la lista de «antes de abrir al público» ---


def test_hay_catorce_cosas_obligatorias_y_tres_recomendadas():
    lista = estado.lista_de_lanzamiento()
    assert lista["obligatorios_total"] == 14 and len([i for i in lista["items"] if not i["obligatorio"]]) == 3


def test_recien_instalado_casi_todo_falta(settings):
    settings.EMAIL_HOST, settings.USAR_HTTPS, settings.CABECERA_IP_CLIENTE = "", False, ""
    lista = estado.lista_de_lanzamiento()
    listos = {i["texto"].split(" (")[0] for i in lista["items"] if i["listo"] and i["obligatorio"]}
    assert listos == {"El modo de depuración está apagado", "El límite de intentos está encendido"}


def test_el_correo_configurado(settings):
    settings.EMAIL_HOST = ""
    assert not item(estado.lista_de_lanzamiento(), "El correo del sitio")["listo"]
    settings.EMAIL_HOST = "smtp.example.com"
    assert item(estado.lista_de_lanzamiento(), "El correo del sitio")["listo"]


def test_el_correo_de_contacto():
    assert not item(estado.lista_de_lanzamiento(), "Hay un correo de contacto")["listo"]
    ajustes = AjustesSitio.cargar(); ajustes.correo_contacto = "contacto@example.com"; ajustes.save()
    assert item(estado.lista_de_lanzamiento(), "Hay un correo de contacto")["listo"]


def test_el_qr_de_cobro():
    assert not item(estado.lista_de_lanzamiento(), "Hay un código QR")["listo"]
    ajustes = AjustesSitio.cargar(); ajustes.qr_pago.save("qr.png", ContentFile(b"x")); ajustes.save()
    assert item(estado.lista_de_lanzamiento(), "Hay un código QR")["listo"]


def test_los_datos_de_la_transferencia_vacios_o_en_blanco_no_cuentan():
    ajustes = AjustesSitio.cargar()
    ajustes.datos_transferencia = "   \n  "; ajustes.save()
    assert not item(estado.lista_de_lanzamiento(), "Están los datos")["listo"]
    ajustes.datos_transferencia = "Banco X, cuenta 123"; ajustes.save()
    assert item(estado.lista_de_lanzamiento(), "Están los datos")["listo"]


@pytest.mark.parametrize("slug, titulo", [(s, t) for s, t, _ in PAGINAS])
def test_cada_texto_legal_esta_listo_solo_si_esta_publicado_y_sin_partes_por_completar(slug, titulo):
    clave = f"«{titulo}» está publicada"
    assert not item(estado.lista_de_lanzamiento(), clave)["listo"]  # los borradores sembrados por la migración
    Pagina.objects.filter(slug=slug).update(publicada=True)  # publicada, pero todavía con [COMPLETAR]
    assert not item(estado.lista_de_lanzamiento(), clave)["listo"]
    Pagina.objects.filter(slug=slug).update(contenido="Texto ya completo, sin marcas.")
    assert item(estado.lista_de_lanzamiento(), clave)["listo"]


def test_si_falta_la_pagina_legal_no_se_rompe():
    Pagina.objects.filter(slug="cookies").delete()
    assert not item(estado.lista_de_lanzamiento(), "«Política de cookies»")["listo"]


def test_un_curso_publicado(curso):
    assert not item(estado.lista_de_lanzamiento(), "Hay al menos un curso")["listo"]  # el curso es un borrador
    curso.publicado = True; curso.save()
    assert item(estado.lista_de_lanzamiento(), "Hay al menos un curso")["listo"]


@pytest.mark.parametrize("ajuste, valor_listo, valor_falta, empieza", [
    ("USAR_HTTPS", True, False, "El sitio declara"),
    ("CABECERA_IP_CLIENTE", "X-Real-IP", "", "Se conoce la IP"),
    ("DEBUG", False, True, "El modo de depuración"),
    ("LIMITAR_INTENTOS", True, False, "El límite de intentos"),
    ("AVISOS_DE_ERRORES", ["dueno@example.com"], [], "Te avisan por correo"),
    ("SITIO_URL", "https://lms.example.com", "", "La dirección pública"),
])
def test_los_ajustes_del_entorno(settings, ajuste, valor_listo, valor_falta, empieza):
    setattr(settings, ajuste, valor_falta)
    assert not item(estado.lista_de_lanzamiento(), empieza)["listo"]
    setattr(settings, ajuste, valor_listo)
    assert item(estado.lista_de_lanzamiento(), empieza)["listo"]


def test_la_descripcion_del_sitio_es_recomendada():
    ajustes = AjustesSitio.cargar(); ajustes.descripcion_sitio = ""; ajustes.save()
    i = item(estado.lista_de_lanzamiento(), "Hay una descripción")
    assert not i["listo"] and not i["obligatorio"]
    ajustes.descripcion_sitio = "Cursos en línea"; ajustes.save()
    assert item(estado.lista_de_lanzamiento(), "Hay una descripción")["listo"]


def test_con_todo_listo_no_falta_nada(settings, curso):
    settings.EMAIL_HOST, settings.USAR_HTTPS, settings.CABECERA_IP_CLIENTE = "smtp.example.com", True, "X-Real-IP"
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto, ajustes.datos_transferencia = "contacto@example.com", "Banco X, cuenta 123"
    ajustes.qr_pago.save("qr.png", ContentFile(b"x")); ajustes.save()
    for slug, _, _ in PAGINAS:
        Pagina.objects.filter(slug=slug).update(publicada=True, contenido="Texto completo.")
    curso.publicado = True; curso.save()
    lista = estado.lista_de_lanzamiento()
    assert (lista["obligatorios_listos"], lista["obligatorios_total"]) == (14, 14) and estado.resumen_corto()["faltan"] == 0


def test_la_pagina_dice_cuantas_obligatorias_estan_listas(dueno_en_sesion):
    assert "obligatorias listas" in pagina(dueno_en_sesion) and "de 14 obligatorias" in pagina(dueno_en_sesion)


def test_la_pagina_distingue_listo_falta_y_recomendado(dueno_en_sesion):
    html = pagina(dueno_en_sesion)
    assert "<strong>Listo</strong>" in html and "<strong>FALTA</strong>" in html and "Recomendado" in html


def test_la_pagina_dice_como_arreglar_lo_que_falta(dueno_en_sesion):
    html = pagina(dueno_en_sesion)
    assert "Ajustes del sitio → Cobro: QR y transferencia." in html and "EMAIL_HOST" in html


def test_lo_que_ya_esta_listo_no_repite_como_arreglarlo(dueno_en_sesion, curso):
    curso.publicado = True; curso.save()
    assert "Cursos → Cursos: marcar «Publicado»." not in pagina(dueno_en_sesion)


# --- no muestra secretos ---


def test_la_pagina_nunca_muestra_el_valor_de_ningun_ajuste(dueno_en_sesion, settings):
    settings.EMAIL_HOST, settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD = "smtp.secreto.example", "usuario-secreto", "PASSWORD-SECRETA-123"
    settings.DEFAULT_FROM_EMAIL, settings.SITIO_URL, settings.AVISOS_DE_ERRORES = "remitente-secreto@example.com", "https://secreto.example", ["aviso-secreto@example.com"]
    ajustes = AjustesSitio.cargar()
    ajustes.correo_contacto, ajustes.datos_transferencia = "contacto-privado@example.com", "CUENTA-1234-SECRETA"
    ajustes.save()
    html = pagina(dueno_en_sesion) + dueno_en_sesion.get("/admin/").content.decode()
    for secreto in ("smtp.secreto.example", "usuario-secreto", "PASSWORD-SECRETA-123", "remitente-secreto", "secreto.example", "aviso-secreto", "contacto-privado", "CUENTA-1234-SECRETA", settings.SECRET_KEY):
        assert secreto not in html, secreto


def test_la_pagina_no_trae_scripts_en_linea(dueno_en_sesion):
    import re
    assert [m for m in re.findall(r"<script\b[^>]*>", pagina(dueno_en_sesion)) if "src=" not in m] == []


def test_la_pagina_hace_pocas_consultas(dueno_en_sesion, django_assert_max_num_queries):
    with django_assert_max_num_queries(40):
        dueno_en_sesion.get(URL)
