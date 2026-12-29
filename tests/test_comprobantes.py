"""El comprobante de pago y el QR de cobro (etapa 45): cómo se revisan y dónde se guardan. Son funciones sueltas: sin base de datos."""
import io
from types import SimpleNamespace

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from cursos.comprobantes import ruta_comprobante, tipo_de, validar_comprobante
from paginas.apariencia import ruta_qr, validar_qr

MB = 1024 * 1024  # los límites se escriben con números a propósito: si alguien cambia la regla, estas pruebas deben avisar


def imagen(nombre, formato="PNG", ancho=20, alto=10):
    buffer = io.BytesIO()
    Image.new("RGB", (ancho, alto), "#aa3322").save(buffer, format=formato)
    return SimpleUploadedFile(nombre, buffer.getvalue())


def codigo(excepcion):
    return excepcion.value.code


# --- validar_comprobante ---


@pytest.mark.parametrize("nombre,formato", [("a.png", "PNG"), ("a.jpg", "JPEG"), ("a.jpeg", "JPEG"), ("a.webp", "WEBP"), ("FOTO.PNG", "PNG")])
def test_una_foto_de_verdad_pasa_la_revision(nombre, formato):
    validar_comprobante(imagen(nombre, formato))


def test_un_pdf_de_verdad_pasa_la_revision():
    validar_comprobante(SimpleUploadedFile("pago.pdf", b"%PDF-1.7\nlo que sea"))


def test_un_archivo_que_no_empieza_como_pdf_no_pasa_aunque_se_llame_pdf():
    with pytest.raises(ValidationError) as error:
        validar_comprobante(SimpleUploadedFile("pago.pdf", b"MZ\x90\x00 esto es un programa"))
    assert codigo(error) == "no_es_pdf"


def test_un_programa_disfrazado_de_foto_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_comprobante(SimpleUploadedFile("pago.png", b"MZ\x90\x00 esto es un programa"))
    assert codigo(error) == "no_es_imagen"


def test_una_foto_con_la_extension_equivocada_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_comprobante(imagen("pago.png", "JPEG"))
    assert codigo(error) == "no_coincide"


@pytest.mark.parametrize("nombre", ["pago.gif", "pago.svg", "pago.exe", "pago.html", "pago", "pago.png.exe", "pago.docx"])
def test_una_extension_que_no_es_foto_ni_pdf_no_pasa(nombre):
    with pytest.raises(ValidationError) as error:
        validar_comprobante(SimpleUploadedFile(nombre, b"%PDF-1.4"))
    assert codigo(error) == "formato" and "PDF" in error.value.message  # el aviso nombra también el PDF, no solo las fotos


def test_un_archivo_de_mas_de_5_mb_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_comprobante(SimpleUploadedFile("pago.pdf", b"%PDF-" + b"0" * (5 * MB)))
    assert codigo(error) == "muy_grande"


def test_un_archivo_de_justo_5_mb_pasa():
    validar_comprobante(SimpleUploadedFile("pago.pdf", b"%PDF-" + b"0" * (5 * MB - 5)))


def test_una_foto_con_demasiados_pixeles_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_comprobante(imagen("pago.png", ancho=12001, alto=1))
    assert codigo(error) == "muy_grande"


def test_una_foto_del_tamano_maximo_pasa():
    validar_comprobante(imagen("pago.png", ancho=12000, alto=1))
    validar_comprobante(imagen("pago.png", ancho=1, alto=12000))


def test_un_archivo_que_ya_estaba_guardado_no_se_vuelve_a_revisar():
    ya_guardado = SimpleNamespace(_committed=True, name="pago.exe", size=10**9)
    validar_comprobante(ya_guardado)  # no lanza nada: se revisó cuando se subió


@pytest.mark.parametrize("archivo", [imagen("pago.png"), SimpleUploadedFile("pago.pdf", b"%PDF-1.4 con algo de contenido")])
def test_la_revision_deja_el_archivo_listo_para_guardarse(archivo):
    validar_comprobante(archivo)
    assert archivo.tell() == 0


# --- dónde se guarda ---


def test_el_comprobante_se_guarda_con_un_nombre_generado_y_no_con_el_del_navegador():
    ruta = ruta_comprobante(SimpleNamespace(pk=7), "mi-pago-de-ana.PNG")
    assert ruta.startswith("comprobantes/pedido-7-") and ruta.endswith(".png")
    assert "ana" not in ruta


def test_un_nombre_con_rutas_raras_no_sale_de_la_carpeta():
    ruta = ruta_comprobante(SimpleNamespace(pk=7), "../../etc/pago.pdf")
    assert ruta.startswith("comprobantes/pedido-7-") and ".." not in ruta and ruta.count("/") == 1


def test_una_extension_no_permitida_se_descarta_al_guardar():
    assert "." not in ruta_comprobante(SimpleNamespace(pk=7), "programa.exe")


def test_dos_comprobantes_del_mismo_pedido_no_se_pisan():
    pedido = SimpleNamespace(pk=7)
    assert ruta_comprobante(pedido, "a.png") != ruta_comprobante(pedido, "a.png")


@pytest.mark.parametrize("nombre,tipo", [("a.png", "image/png"), ("a.JPG", "image/jpeg"), ("a.jpeg", "image/jpeg"), ("a.webp", "image/webp"), ("a.pdf", "application/pdf")])
def test_el_tipo_de_contenido_sale_de_la_extension(nombre, tipo):
    assert tipo_de(nombre) == tipo


def test_una_extension_desconocida_se_entrega_como_datos_sin_tipo():
    assert tipo_de("a.html") == "application/octet-stream"


# --- el QR de cobro ---


def test_un_qr_png_pasa_la_revision():
    validar_qr(imagen("qr.png"))


def test_un_qr_svg_no_pasa_porque_puede_llevar_scripts():
    with pytest.raises(ValidationError) as error:
        validar_qr(SimpleUploadedFile("qr.svg", b"<svg onload='alert(1)'></svg>"))
    assert codigo(error) == "formato"


def test_un_qr_disfrazado_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_qr(SimpleUploadedFile("qr.png", b"no soy una imagen"))
    assert codigo(error) == "no_es_imagen"


def qr_de_peso(bytes_en_total):
    """Un PNG de verdad con relleno al final hasta pesar justo `bytes_en_total` (los programas de imagen ignoran lo que sobra)."""
    base = imagen("qr.png").read()
    return SimpleUploadedFile("qr.png", base + b"0" * (bytes_en_total - len(base)))


def test_un_qr_de_mas_de_2_mb_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_qr(qr_de_peso(2 * MB + 1))
    assert codigo(error) == "muy_grande"


def test_un_qr_de_justo_2_mb_pasa():
    validar_qr(qr_de_peso(2 * MB))


def test_un_qr_de_mas_de_3000_pixeles_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_qr(imagen("qr.png", ancho=3001, alto=1))
    assert codigo(error) == "muy_grande"


def test_un_qr_de_justo_3000_pixeles_pasa():
    validar_qr(imagen("qr.png", ancho=3000, alto=1))
    validar_qr(imagen("qr.png", ancho=1, alto=3000))


def test_un_qr_con_la_extension_equivocada_no_pasa():
    with pytest.raises(ValidationError) as error:
        validar_qr(imagen("qr.png", "JPEG"))
    assert codigo(error) == "no_coincide"


def test_el_qr_se_guarda_con_un_nombre_generado():
    ruta = ruta_qr(None, "mi qr.PNG")
    assert ruta.startswith("sitio/qr-pago-") and ruta.endswith(".png") and "mi" not in ruta


def test_una_extension_no_permitida_se_descarta_al_guardar_el_qr():
    assert "." not in ruta_qr(None, "programa.exe")
