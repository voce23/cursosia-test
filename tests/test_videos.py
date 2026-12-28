"""Reconocer el video de YouTube dentro de un enlace: es una función pura, no necesita la base de datos."""
import pytest

from cursos.videos import id_de_youtube

ID = "jNQXAC9IVRw"


# ---------- reconocer el video de YouTube ----------

@pytest.mark.parametrize("enlace", [
    pytest.param(f"https://www.youtube.com/watch?v={ID}", id="watch"),
    pytest.param(f"https://www.youtube.com/watch?v={ID}&t=42s", id="watch-con-tiempo"),
    pytest.param(f"https://www.youtube.com/watch?list=PL123&v={ID}", id="watch-v-despues"),
    pytest.param(f"https://youtu.be/{ID}", id="youtu-be"),
    pytest.param(f"https://youtu.be/{ID}?si=abc", id="youtu-be-con-parametros"),
    pytest.param(f"https://www.youtube.com/embed/{ID}", id="embed"),
    pytest.param(f"https://www.youtube.com/shorts/{ID}", id="shorts"),
    pytest.param(f"https://m.youtube.com/watch?v={ID}", id="movil"),
    pytest.param(f"https://www.youtube-nocookie.com/embed/{ID}", id="nocookie"),
    pytest.param(f"  https://www.youtube.com/watch?v={ID}  ", id="con-espacios"),
])
def test_reconoce_las_formas_de_un_enlace_de_youtube(enlace):
    assert id_de_youtube(enlace) == ID


@pytest.mark.parametrize("enlace", [
    pytest.param("", id="vacio"),
    pytest.param("no es un enlace", id="texto"),
    pytest.param("https://vimeo.com/123456789", id="otro-servicio"),
    pytest.param(f"https://sitio-malo.example/watch?v={ID}", id="otro-servidor"),
    pytest.param(f"https://youtube.com.sitio-malo.example/watch?v={ID}", id="servidor-parecido"),
    pytest.param("https://www.youtube.com/watch?v=corto", id="id-muy-corto"),
    pytest.param("https://www.youtube.com/watch?v=<script>alert(1)</script>", id="id-con-codigo"),
    pytest.param("https://www.youtube.com/watch", id="sin-id"),
    pytest.param("https://www.youtube.com/channel/UC1234567890", id="canal"),
    pytest.param(f"javascript:alert('{ID}')", id="javascript"),
    pytest.param(f"ftp://www.youtube.com/watch?v={ID}", id="otro-protocolo"),
])
def test_un_enlace_que_no_es_un_video_de_youtube_da_texto_vacio(enlace):
    assert id_de_youtube(enlace) == ""


def test_id_de_youtube_acepta_un_valor_nulo():
    assert id_de_youtube(None) == ""
