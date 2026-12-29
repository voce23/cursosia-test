"""Aprobar y rechazar un pedido (etapa 46): la inscripción, que aprobar dos veces no duplique nada, y lo que ve cada quien."""
from types import SimpleNamespace

import pytest
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import RequestFactory
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from cursos import pagos
from cursos.admin import PedidoAdmin
from cursos.models import Inscripcion, Pedido
from cursos.pagos import MOTIVO_MAXIMO, PagoError, aprobar, rechazar, subir_comprobante
from cursos.roles import GRUPO_INSTRUCTOR

pytestmark = pytest.mark.django_db

Usuario = get_user_model()


@pytest.fixture
def dueno(db):
    return Usuario.objects.create_superuser(username="duena", password="clave-de-prueba-123", email="duena@ejemplo.com")


@pytest.fixture
def con_comprobante(pedido, subida_png):
    return subir_comprobante(pedido.pk, subida_png())


@pytest.fixture
def muchos_pedidos(curso_de_pago, subida_png):
    """Tres pedidos en revisión de tres personas distintas."""
    pedidos = []
    for numero in range(3):
        persona = Usuario.objects.create_user(username=f"persona{numero}", password="clave-de-prueba-123")
        pedido = Pedido.objects.create(alumno=persona, curso=curso_de_pago, monto=49, moneda="Bs")
        pedidos.append(subir_comprobante(pedido.pk, subida_png()))
    return pedidos


def entrar_como(client, usuario):
    client.force_login(usuario)
    return client


def inscripciones(alumno, curso):
    return Inscripcion.objects.filter(alumno=alumno, curso=curso)


# --- aprobar (el servicio) ---


def test_aprobar_deja_el_pedido_aprobado_y_a_la_persona_inscrita_con_origen_pago(con_comprobante, dueno, alumno, curso_de_pago):
    pedido, cambio = aprobar(con_comprobante.pk, dueno)
    pedido.refresh_from_db()
    inscripcion = inscripciones(alumno, curso_de_pago).get()
    assert cambio and pedido.estado == "aprobado" and inscripcion.origen == "pago"


def test_aprobar_anota_quien_lo_hizo_y_cuando(con_comprobante, dueno):
    pedido, _ = aprobar(con_comprobante.pk, dueno)
    pedido.refresh_from_db()
    assert pedido.revisado_por == dueno and pedido.revisado is not None


def test_aprobar_dos_veces_no_duplica_la_inscripcion(con_comprobante, dueno, alumno, curso_de_pago):
    aprobar(con_comprobante.pk, dueno)
    _, cambio = aprobar(con_comprobante.pk, dueno)
    assert not cambio and inscripciones(alumno, curso_de_pago).count() == 1


def test_aprobar_la_segunda_vez_no_cambia_la_fecha_ni_quien_lo_aprobo(con_comprobante, dueno):
    primero, _ = aprobar(con_comprobante.pk, dueno)
    otro = Usuario.objects.create_superuser(username="otro", password="clave-de-prueba-123")
    segundo, _ = aprobar(con_comprobante.pk, otro)
    assert segundo.revisado == primero.revisado and segundo.revisado_por == dueno


def test_si_el_dueno_ya_la_habia_inscrito_a_mano_esa_inscripcion_se_respeta(con_comprobante, dueno, alumno, curso_de_pago):
    Inscripcion.objects.create(alumno=alumno, curso=curso_de_pago, origen="manual")
    aprobar(con_comprobante.pk, dueno)
    assert inscripciones(alumno, curso_de_pago).count() == 1 and inscripciones(alumno, curso_de_pago).get().origen == "manual"


def test_se_puede_aprobar_sin_comprobante(pedido, dueno, alumno, curso_de_pago):
    aprobar(pedido.pk, dueno)  # un pago en efectivo o por WhatsApp
    assert inscripciones(alumno, curso_de_pago).exists()


def test_se_puede_aprobar_un_pedido_rechazado_y_se_borra_el_motivo(con_comprobante, dueno):
    rechazar(con_comprobante.pk, dueno, "No se ve el monto")
    pedido, cambio = aprobar(con_comprobante.pk, dueno)
    pedido.refresh_from_db()
    assert cambio and pedido.estado == "aprobado" and pedido.motivo_rechazo == ""


def test_aprobar_bloquea_el_pedido_mientras_se_decide(con_comprobante, dueno):
    with CaptureQueriesContext(connection) as consultas:
        aprobar(con_comprobante.pk, dueno)
    assert any("FOR UPDATE" in c["sql"].upper() for c in consultas)


def test_si_la_inscripcion_falla_el_pedido_no_queda_aprobado(con_comprobante, dueno, monkeypatch):
    def falla(*args, **kwargs):
        raise RuntimeError("la base se cayó")

    monkeypatch.setattr(pagos.Inscripcion.objects, "get_or_create", falla)
    with pytest.raises(RuntimeError):
        aprobar(con_comprobante.pk, dueno)
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "en_revision" and con_comprobante.revisado is None


def test_aprobar_un_pedido_que_no_existe_da_un_error_claro(dueno):
    with pytest.raises(Pedido.DoesNotExist):
        aprobar(99999, dueno)


def test_despues_de_aprobar_la_persona_entra_a_las_lecciones(client, con_comprobante, dueno, alumno, curso_de_pago):
    leccion = curso_de_pago.modulos.first().lecciones.first()
    assert entrar_como(client, alumno).get(leccion.get_absolute_url()).status_code == 302  # antes: vuelve al curso
    aprobar(con_comprobante.pk, dueno)
    assert client.get(leccion.get_absolute_url()).status_code == 200


# --- rechazar (el servicio) ---


def test_rechazar_guarda_el_motivo_y_quien_lo_hizo(con_comprobante, dueno):
    pedido, cambio = rechazar(con_comprobante.pk, dueno, "No se ve el monto")
    pedido.refresh_from_db()
    assert cambio and pedido.estado == "rechazado" and pedido.motivo_rechazo == "No se ve el monto"
    assert pedido.revisado_por == dueno and pedido.revisado is not None


def test_rechazar_no_inscribe_a_nadie(con_comprobante, dueno, alumno, curso_de_pago):
    rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    assert not inscripciones(alumno, curso_de_pago).exists()


def test_el_motivo_se_limpia_de_espacios_y_saltos_de_linea(con_comprobante, dueno):
    pedido, _ = rechazar(con_comprobante.pk, dueno, "  No se ve\n\n   el monto  ")
    assert pedido.motivo_rechazo == "No se ve el monto"


@pytest.mark.parametrize("motivo", ["", "   ", "\n\t", None])
def test_rechazar_sin_motivo_no_se_puede(con_comprobante, dueno, motivo):
    with pytest.raises(PagoError, match="Escribe el motivo"):
        rechazar(con_comprobante.pk, dueno, motivo)
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "en_revision"


def test_el_motivo_de_300_letras_pasa_y_el_de_301_no(con_comprobante, dueno):
    assert MOTIVO_MAXIMO == 300
    with pytest.raises(PagoError, match="301 letras"):
        rechazar(con_comprobante.pk, dueno, "a" * 301)
    pedido, _ = rechazar(con_comprobante.pk, dueno, "a" * 300)
    assert len(pedido.motivo_rechazo) == 300


def test_un_pedido_aprobado_no_se_rechaza_y_su_inscripcion_sigue(con_comprobante, dueno, alumno, curso_de_pago):
    aprobar(con_comprobante.pk, dueno)
    with pytest.raises(PagoError, match="ya está aprobado"):
        rechazar(con_comprobante.pk, dueno, "Me arrepentí")
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "aprobado" and inscripciones(alumno, curso_de_pago).count() == 1


def test_un_pedido_sin_comprobante_no_se_rechaza(pedido, dueno):
    with pytest.raises(PagoError, match="no hay nada que rechazar"):
        rechazar(pedido.pk, dueno, "Falta el comprobante")


def test_rechazar_dos_veces_no_cambia_nada_la_segunda(con_comprobante, dueno):
    primero, _ = rechazar(con_comprobante.pk, dueno, "Primer motivo")
    segundo, cambio = rechazar(con_comprobante.pk, dueno, "Otro motivo")
    assert not cambio and segundo.motivo_rechazo == "Primer motivo" and segundo.revisado == primero.revisado


def test_rechazar_bloquea_el_pedido_mientras_se_decide(con_comprobante, dueno):
    with CaptureQueriesContext(connection) as consultas:
        rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    assert any("FOR UPDATE" in c["sql"].upper() for c in consultas)


def test_tras_un_rechazo_la_persona_sube_otro_comprobante_y_la_revision_anterior_ya_no_vale(con_comprobante, dueno, subida_png):
    rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    pedido = subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    pedido.refresh_from_db()
    assert pedido.estado == "en_revision" and pedido.revisado is None and pedido.revisado_por is None


def test_el_recorrido_completo_rechazo_nuevo_comprobante_y_aprobacion(con_comprobante, dueno, alumno, curso_de_pago, subida_png):
    rechazar(con_comprobante.pk, dueno, "Foto borrosa")
    subir_comprobante(con_comprobante.pk, subida_png("otro.png"))
    aprobar(con_comprobante.pk, dueno)
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "aprobado" and inscripciones(alumno, curso_de_pago).count() == 1


# --- lo que ve la persona ---


def test_la_persona_aprobada_ve_su_pedido_aprobado_y_ya_no_el_boton_de_comprar(client, con_comprobante, dueno, alumno, curso_de_pago):
    aprobar(con_comprobante.pk, dueno)
    entrar_como(client, alumno)
    assert "Tu pago fue aprobado" in client.get(con_comprobante.get_absolute_url()).content.decode()
    curso = client.get(curso_de_pago.get_absolute_url()).content.decode()
    assert "Estás inscrito en este curso" in curso and reverse("cursos:comprar", args=[curso_de_pago.slug]) not in curso


def test_mi_cuenta_muestra_el_curso_comprado_entre_mis_cursos(client, con_comprobante, dueno, alumno, curso_de_pago):
    aprobar(con_comprobante.pk, dueno)
    html = entrar_como(client, alumno).get(reverse("cuentas:mi_cuenta")).content.decode()
    assert curso_de_pago.titulo in html and "Aprobado" in html


def test_la_persona_rechazada_lee_el_motivo(client, con_comprobante, dueno, alumno):
    rechazar(con_comprobante.pk, dueno, "El monto no coincide")
    assert "El monto no coincide" in entrar_como(client, alumno).get(con_comprobante.get_absolute_url()).content.decode()


# --- la ficha en el panel ---


def ficha(pedido):
    return reverse("admin:cursos_pedido_change", args=[pedido.pk])


def decidir(admin_client, pedido, decision="", motivo="", **extra):
    return admin_client.post(ficha(pedido), {"decision": decision, "motivo_rechazo": motivo, **extra})


def test_la_ficha_ofrece_decidir_y_escribir_el_motivo(admin_client, con_comprobante):
    html = admin_client.get(ficha(con_comprobante)).content.decode()
    assert 'name="decision"' in html and 'name="motivo_rechazo"' in html and "Aprobar: la persona queda inscrita" in html


def test_la_ficha_no_ofrece_editar_el_dinero_ni_a_la_persona(admin_client, con_comprobante):
    html = admin_client.get(ficha(con_comprobante)).content.decode()
    for campo in ("monto", "moneda", "alumno", "curso", "estado", "comprobante"):
        assert f'name="{campo}"' not in html


def test_aprobar_desde_la_ficha_inscribe_y_avisa(admin_client, con_comprobante, alumno, curso_de_pago):
    respuesta = decidir(admin_client, con_comprobante, "aprobar")
    mensajes = [str(m) for m in respuesta.wsgi_request._messages]
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 302 and con_comprobante.estado == "aprobado" and inscripciones(alumno, curso_de_pago).count() == 1
    assert any("aprobado: ana quedó inscrito" in m for m in mensajes)


def test_aprobar_dos_veces_desde_la_ficha_no_duplica_y_lo_dice(admin_client, con_comprobante, alumno, curso_de_pago):
    decidir(admin_client, con_comprobante, "aprobar")
    respuesta = decidir(admin_client, con_comprobante, "aprobar")
    assert any("ya estaba aprobado" in str(m) for m in respuesta.wsgi_request._messages) and inscripciones(alumno, curso_de_pago).count() == 1


def test_rechazar_desde_la_ficha_guarda_el_motivo(admin_client, con_comprobante):
    decidir(admin_client, con_comprobante, "rechazar", "No se ve el monto")
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "rechazado" and con_comprobante.motivo_rechazo == "No se ve el monto"


def test_rechazar_sin_motivo_vuelve_a_la_ficha_con_el_aviso_y_no_cambia_nada(admin_client, con_comprobante):
    respuesta = decidir(admin_client, con_comprobante, "rechazar", "   ")
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 200 and "Escribe el motivo" in respuesta.content.decode() and con_comprobante.estado == "en_revision"


def test_rechazar_un_pedido_aprobado_desde_la_ficha_da_error_y_no_cambia_nada(admin_client, con_comprobante, dueno):
    aprobar(con_comprobante.pk, dueno)
    respuesta = decidir(admin_client, con_comprobante, "rechazar", "Me arrepentí")
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 200 and "ya está aprobado" in respuesta.content.decode() and con_comprobante.estado == "aprobado"


def test_rechazar_un_pedido_sin_comprobante_da_error(admin_client, pedido):
    respuesta = decidir(admin_client, pedido, "rechazar", "Falta")
    assert respuesta.status_code == 200 and "no hay nada que rechazar" in respuesta.content.decode()


def test_guardar_la_ficha_sin_decision_no_guarda_nada_ni_el_motivo(admin_client, con_comprobante):
    respuesta = decidir(admin_client, con_comprobante, "", "Un motivo suelto")
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 302 and con_comprobante.estado == "en_revision" and con_comprobante.motivo_rechazo == ""


def test_la_ficha_no_deja_cambiar_el_dinero_ni_el_estado_ni_a_la_persona(admin_client, con_comprobante, alumno, curso_de_pago):
    otra = Usuario.objects.create_user(username="beto", password="clave-de-prueba-123")
    decidir(admin_client, con_comprobante, "", "", monto="1", moneda="USD", estado="aprobado", alumno=otra.pk, curso=curso_de_pago.pk)
    con_comprobante.refresh_from_db()
    assert (con_comprobante.monto, con_comprobante.moneda, con_comprobante.estado, con_comprobante.alumno) == (49, "Bs", "en_revision", alumno)
    assert not Inscripcion.objects.exists()


def test_una_decision_inventada_no_se_acepta(admin_client, con_comprobante):
    respuesta = decidir(admin_client, con_comprobante, "regalar")
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 200 and con_comprobante.estado == "en_revision"


def test_decidir_en_la_ficha_queda_en_el_historial_del_panel(admin_client, con_comprobante, dueno):
    decidir(admin_client, con_comprobante, "rechazar", "Foto borrosa")
    entrada = LogEntry.objects.filter(object_id=str(con_comprobante.pk), action_flag=CHANGE, change_message__startswith="Rechazado").get()
    assert "Foto borrosa" in entrada.change_message


def test_no_se_puede_borrar_un_pedido_desde_el_panel(admin_client, con_comprobante):
    assert admin_client.post(reverse("admin:cursos_pedido_delete", args=[con_comprobante.pk]), {"post": "yes"}).status_code == 403
    assert Pedido.objects.filter(pk=con_comprobante.pk).exists()


# --- la acción «Aprobar» de la lista ---


def correr_accion(admin_client, pedidos, accion="aprobar_pedidos"):
    return admin_client.post(
        reverse("admin:cursos_pedido_changelist"), {"action": accion, "_selected_action": [p.pk for p in pedidos]}, follow=True
    )


def test_la_accion_aprueba_varios_pedidos_y_inscribe_a_todos(admin_client, muchos_pedidos, curso_de_pago):
    respuesta = correr_accion(admin_client, muchos_pedidos)
    assert "3 pedidos aprobados" in respuesta.content.decode()
    assert Inscripcion.objects.filter(curso=curso_de_pago, origen="pago").count() == 3
    assert set(Pedido.objects.values_list("estado", flat=True)) == {"aprobado"}


def test_correr_la_accion_otra_vez_no_duplica_y_dice_cuantos_ya_estaban(admin_client, muchos_pedidos, curso_de_pago):
    correr_accion(admin_client, muchos_pedidos)
    respuesta = correr_accion(admin_client, muchos_pedidos)
    assert "3 ya estaban aprobados" in respuesta.content.decode() and Inscripcion.objects.filter(curso=curso_de_pago).count() == 3


def test_la_accion_con_uno_nuevo_y_otro_ya_aprobado_cuenta_cada_uno(admin_client, muchos_pedidos, dueno):
    aprobar(muchos_pedidos[0].pk, dueno)
    html = correr_accion(admin_client, muchos_pedidos).content.decode()
    assert "2 pedidos aprobados" in html and "1 ya estaba aprobado" in html


def test_la_accion_con_un_solo_pedido_habla_en_singular(admin_client, muchos_pedidos):
    assert "1 pedido aprobado: las personas ya están inscritas" in correr_accion(admin_client, muchos_pedidos[:1]).content.decode()


def test_la_accion_solo_toca_los_pedidos_seleccionados(admin_client, muchos_pedidos):
    correr_accion(admin_client, muchos_pedidos[:1])
    assert Pedido.objects.filter(estado="aprobado").count() == 1


def test_la_accion_queda_en_el_historial_con_una_entrada_por_pedido(admin_client, muchos_pedidos):
    correr_accion(admin_client, muchos_pedidos)
    assert LogEntry.objects.filter(change_message="Aprobado desde la lista de pedidos.").count() == 3


def test_la_lista_ofrece_la_accion_de_aprobar_y_no_la_de_borrar(admin_client, muchos_pedidos):
    html = admin_client.get(reverse("admin:cursos_pedido_changelist")).content.decode()
    assert 'value="aprobar_pedidos"' in html and "delete_selected" not in html


def test_quien_no_es_el_dueno_no_aprueba_aunque_tenga_permisos_de_pedidos(client, muchos_pedidos, curso_de_pago):
    miembro = Usuario.objects.create_user(username="miembro", password="clave-de-prueba-123", is_staff=True)
    miembro.user_permissions.add(*Permission.objects.filter(content_type__app_label="cursos", codename__in=["view_pedido", "change_pedido"]))
    entrar_como(client, miembro).post(
        reverse("admin:cursos_pedido_changelist"), {"action": "aprobar_pedidos", "_selected_action": [p.pk for p in muchos_pedidos]}
    )
    assert not Pedido.objects.filter(estado="aprobado").exists() and not Inscripcion.objects.exists()


def test_el_instructor_no_aprueba_ni_siquiera_de_sus_cursos(client, muchos_pedidos, curso_de_pago):
    instructor = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    curso_de_pago.instructor = instructor
    curso_de_pago.save()
    respuesta = entrar_como(client, instructor).post(
        reverse("admin:cursos_pedido_changelist"), {"action": "aprobar_pedidos", "_selected_action": [p.pk for p in muchos_pedidos]}
    )
    assert respuesta.status_code == 403 and not Pedido.objects.filter(estado="aprobado").exists()


def test_el_instructor_no_ve_la_ficha_de_un_pedido(client, con_comprobante):
    instructor = Usuario.objects.create_user(username="ines", password="clave-de-prueba-123", is_staff=True)
    instructor.groups.add(Group.objects.get(name=GRUPO_INSTRUCTOR))
    assert entrar_como(client, instructor).get(ficha(con_comprobante)).status_code == 403


def test_la_lista_muestra_cuando_se_reviso_cada_pedido(admin_client, con_comprobante, dueno):
    aprobar(con_comprobante.pk, dueno)
    assert "Revisado" in admin_client.get(reverse("admin:cursos_pedido_changelist")).content.decode()


def test_en_la_lista_de_inscripciones_la_compra_figura_como_pago_aprobado(admin_client, con_comprobante, dueno):
    aprobar(con_comprobante.pk, dueno)
    assert "Pago aprobado" in admin_client.get(reverse("admin:cursos_inscripcion_changelist")).content.decode()


# --- «solo el dueño», capa por capa ---
# El panel comprueba el permiso en dos sitios (quién puede abrir la ficha o correr la acción, y otra vez dentro de la función). Las
# pruebas de arriba pasan por la primera capa; estas llaman a cada una por separado para que quitar cualquiera de las dos se note.


@pytest.fixture
def miembro(db):
    """Alguien del equipo que NO es el dueño."""
    return Usuario.objects.create_user(username="miembro", password="clave-de-prueba-123", is_staff=True)


def peticion_de(usuario):
    peticion = RequestFactory().post("/")
    peticion.user = usuario
    return peticion


def test_solo_el_dueno_puede_cambiar_y_aprobar_pedidos(miembro, dueno):
    panel = PedidoAdmin(Pedido, site)
    assert panel.has_change_permission(peticion_de(dueno)) and panel.has_aprobar_permission(peticion_de(dueno))
    assert not panel.has_change_permission(peticion_de(miembro)) and not panel.has_aprobar_permission(peticion_de(miembro))


def test_guardar_una_decision_exige_ser_el_dueno_aunque_el_panel_ya_la_haya_dejado_pasar(con_comprobante, miembro):
    formulario = SimpleNamespace(cleaned_data={"decision": "aprobar", "motivo_rechazo": ""})
    with pytest.raises(PermissionDenied):
        PedidoAdmin(Pedido, site).save_model(peticion_de(miembro), con_comprobante, formulario, True)
    con_comprobante.refresh_from_db()
    assert con_comprobante.estado == "en_revision" and not Inscripcion.objects.exists()


def test_la_accion_de_aprobar_exige_ser_el_dueno_aunque_la_hayan_llamado_a_mano(muchos_pedidos, miembro):
    with pytest.raises(PermissionDenied):
        PedidoAdmin(Pedido, site).aprobar_pedidos(peticion_de(miembro), Pedido.objects.all())
    assert not Pedido.objects.filter(estado="aprobado").exists()


def test_un_miembro_con_permisos_de_pedidos_no_decide_desde_la_ficha(client, con_comprobante, miembro):
    miembro.user_permissions.add(*Permission.objects.filter(content_type__app_label="cursos", codename__in=["view_pedido", "change_pedido"]))
    respuesta = entrar_como(client, miembro).post(ficha(con_comprobante), {"decision": "aprobar", "motivo_rechazo": ""})
    con_comprobante.refresh_from_db()
    assert respuesta.status_code == 403 and con_comprobante.estado == "en_revision"
