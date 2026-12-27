"""Pruebas del núcleo de descarga. Ninguna hace peticiones de red reales."""

import pytest

from app import downloader
from app.downloader import (
    CALIDADES,
    ErrorDeRed,
    ErrorDescarga,
    FFmpegAusente,
    URLInvalida,
    VideoRestringido,
    _clasificar_error,
    crear_opciones,
    descargar,
    url_valida,
)

URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


@pytest.fixture
def sin_red(monkeypatch):
    """Hace que cualquier intento de usar yt-dlp falle de inmediato."""

    def prohibido(*args, **kwargs):
        raise AssertionError("No debería haberse llamado a YoutubeDL")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", prohibido)


# --------------------------------------------------------------------------
# Validación de URL
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        "http://ejemplo.com/video",
        "https://vimeo.com/123456",
    ],
)
def test_url_valida(url):
    assert url_valida(url) is True


@pytest.mark.parametrize(
    "url",
    ["", "   ", "youtube.com/watch?v=x", "ftp://ejemplo.com/a", "https://", "texto"],
)
def test_url_invalida(url):
    assert url_valida(url) is False


# --------------------------------------------------------------------------
# Opciones de video
# --------------------------------------------------------------------------
def test_video_opciones_basicas(tmp_path):
    opciones = crear_opciones(URL, formato="video", calidad="1080", carpeta_salida=tmp_path)
    assert opciones["format"] == (
        "bestvideo[height<=1080][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        "bestvideo[height<=1080]+bestaudio[acodec^=mp4a]/"
        "bestvideo[height<=1080]+bestaudio/"
        "best[height<=1080]"
    )
    assert opciones["merge_output_format"] == "mp4"
    assert opciones["noplaylist"] is True
    assert opciones["cachedir"] is False
    assert opciones["ignoreconfig"] is True
    assert "progress_hooks" not in opciones
    assert "postprocessors" not in opciones
    assert "writesubtitles" not in opciones


@pytest.mark.parametrize("calidad", ["360", "720", "1080", "1440", "2160"])
def test_video_calidades(tmp_path, calidad):
    opciones = crear_opciones(URL, calidad=calidad, carpeta_salida=tmp_path)
    assert opciones["format"] == (
        f"bestvideo[height<={calidad}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        f"bestvideo[height<={calidad}]+bestaudio[acodec^=mp4a]/"
        f"bestvideo[height<={calidad}]+bestaudio/"
        f"best[height<={calidad}]"
    )


def test_video_calidad_best(tmp_path):
    opciones = crear_opciones(URL, calidad="best", carpeta_salida=tmp_path)
    assert opciones["format"] == (
        "bestvideo[vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        "bestvideo+bestaudio[acodec^=mp4a]/"
        "bestvideo+bestaudio/"
        "best"
    )
    assert opciones["merge_output_format"] == "mp4"


def test_noplaylist_se_puede_desactivar(tmp_path):
    opciones = crear_opciones(URL, carpeta_salida=tmp_path, noplaylist=False)
    assert opciones["noplaylist"] is False
    assert "playlist_items" not in opciones


def test_noplaylist_limita_urls_de_lista_al_primer_elemento(tmp_path):
    opciones = crear_opciones(URL, carpeta_salida=tmp_path, noplaylist=True)
    assert opciones["noplaylist"] is True
    # yt-dlp ignora noplaylist en playlist?list=…; playlist_items="1" lo limita.
    assert opciones["playlist_items"] == "1"


def test_outtmpl_queda_dentro_de_la_carpeta(tmp_path):
    opciones = crear_opciones(URL, carpeta_salida=tmp_path)
    plantilla = opciones["outtmpl"]
    assert plantilla.endswith("%(title)s [%(id)s].%(ext)s")
    assert str(tmp_path) in plantilla


# --------------------------------------------------------------------------
# Opciones de audio
# --------------------------------------------------------------------------
def test_audio_mp3_192(tmp_path):
    opciones = crear_opciones(URL, formato="audio", calidad="1080", carpeta_salida=tmp_path)
    assert opciones["format"] == "bestaudio/best"
    assert opciones["postprocessors"] == [
        {
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }
    ]
    assert "merge_output_format" not in opciones


def test_audio_ignora_calidad(tmp_path):
    opciones = crear_opciones(URL, formato="audio", calidad="360", carpeta_salida=tmp_path)
    assert opciones["format"] == "bestaudio/best"


# --------------------------------------------------------------------------
# Subtítulos
# --------------------------------------------------------------------------
def test_audio_formato_y_bitrate_configurables(tmp_path):
    opciones = crear_opciones(
        URL, formato="audio", carpeta_salida=tmp_path,
        formato_audio="m4a", bitrate_audio="320",
    )
    assert opciones["postprocessors"] == [
        {
            "key": "FFmpegExtractAudio",
            "preferredcodec": "m4a",
            "preferredquality": "320",
        }
    ]


@pytest.mark.parametrize("formato_audio", ["mp3", "m4a", "opus", "wav"])
def test_audio_formatos_soportados(tmp_path, formato_audio):
    opciones = crear_opciones(
        URL, formato="audio", carpeta_salida=tmp_path, formato_audio=formato_audio
    )
    assert opciones["postprocessors"][0]["preferredcodec"] == formato_audio


@pytest.mark.parametrize("formato_audio", ["aac", "ogg", "", None])
def test_audio_formato_invalido(formato_audio, tmp_path):
    with pytest.raises(ValueError):
        crear_opciones(URL, formato="audio", formato_audio=formato_audio, carpeta_salida=tmp_path)


@pytest.mark.parametrize("bitrate", ["64", "999", "", None])
def test_audio_bitrate_invalido(bitrate, tmp_path):
    with pytest.raises(ValueError):
        crear_opciones(URL, formato="audio", bitrate_audio=bitrate, carpeta_salida=tmp_path)


# --------------------------------------------------------------------------
# Cancelación
# --------------------------------------------------------------------------
def test_hook_de_cancelacion_aborta_si_esta_activo(tmp_path):
    import threading

    from app.downloader import DescargaCancelada

    evento = threading.Event()
    opciones = crear_opciones(URL, carpeta_salida=tmp_path, cancelacion=evento)
    hook = opciones["progress_hooks"][0]
    hook({"status": "downloading"})  # no lanza si no está cancelado
    evento.set()
    with pytest.raises(DescargaCancelada):
        hook({"status": "downloading"})


def test_hook_de_cancelacion_va_antes_que_el_de_progreso(tmp_path):
    import threading

    recibidos = []
    evento = threading.Event()
    opciones = crear_opciones(
        URL, carpeta_salida=tmp_path, al_progreso=recibidos.append, cancelacion=evento
    )
    assert len(opciones["progress_hooks"]) == 2
    opciones["progress_hooks"][0]({"status": "downloading"})
    opciones["progress_hooks"][1]({"status": "downloading"})
    assert len(recibidos) == 1


def test_descargar_cancelada_antes_de_empezar_no_toca_la_red(monkeypatch, sin_red, tmp_path):
    import threading

    from app.downloader import DescargaCancelada

    evento = threading.Event()
    evento.set()
    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    with pytest.raises(DescargaCancelada):
        descargar(URL, carpeta_salida=tmp_path, cancelacion=evento)


# --------------------------------------------------------------------------
# Vista previa (obtener_info) sin red
# --------------------------------------------------------------------------
def test_obtener_info_devuelve_titulo_canal_duracion(monkeypatch):
    class YDLFalso:
        def __init__(self, opciones):
            assert opciones["skip_download"] is True
            assert opciones["noplaylist"] is True

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            assert download is False
            return {"title": "Mi video", "channel": "Canal", "duration": 98}

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    assert downloader.obtener_info(URL) == {
        "titulo": "Mi video",
        "canal": "Canal",
        "duracion": 98,
        "subtitulos": [],
        "automaticos": [],
        "tamanos": {
            "360": None, "720": None, "1080": None,
            "1440": None, "2160": None, "best": None, "audio": None,
        },
    }


def test_obtener_info_toma_primera_entrada_de_lista(monkeypatch):
    class YDLFalso:
        def __init__(self, opciones):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            return {"entries": [{"title": "Uno", "uploader": "Autor", "duration": None}]}

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    assert downloader.obtener_info(URL) == {
        "titulo": "Uno",
        "canal": "Autor",
        "duracion": None,
        "subtitulos": [],
        "automaticos": [],
        "tamanos": {
            "360": None, "720": None, "1080": None,
            "1440": None, "2160": None, "best": None, "audio": None,
        },
    }


def test_obtener_info_url_invalida(sin_red):
    with pytest.raises(URLInvalida):
        downloader.obtener_info("no-es-url")


def test_obtener_info_clasifica_errores(monkeypatch):
    class YDLFalso:
        def __init__(self, opciones):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            raise downloader.DownloadError("Private video")

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    with pytest.raises(VideoRestringido):
        downloader.obtener_info(URL)


def test_subtitulos_activados(tmp_path):
    opciones = crear_opciones(URL, subtitulos=True, carpeta_salida=tmp_path)
    assert opciones["writesubtitles"] is True
    assert opciones["subtitleslangs"] == ["es", "en"]


def test_subtitulos_desactivados(tmp_path):
    opciones = crear_opciones(URL, subtitulos=False, carpeta_salida=tmp_path)
    assert "writesubtitles" not in opciones
    assert "subtitleslangs" not in opciones


# --------------------------------------------------------------------------
# Hook de progreso
# --------------------------------------------------------------------------
def test_hook_de_progreso_recibe_estado(tmp_path):
    recibidos = []
    opciones = crear_opciones(
        URL, carpeta_salida=tmp_path, al_progreso=recibidos.append
    )
    assert len(opciones["progress_hooks"]) == 1
    estado = {"status": "downloading", "downloaded_bytes": 10, "total_bytes": 100}
    opciones["progress_hooks"][0](estado)
    assert recibidos == [estado]


def test_un_hook_que_falla_no_rompe_la_descarga(tmp_path):
    def callback_roto(_estado):
        raise RuntimeError("fallo de la interfaz")

    opciones = crear_opciones(URL, carpeta_salida=tmp_path, al_progreso=callback_roto)
    # No debe propagar la excepción.
    opciones["progress_hooks"][0]({"status": "finished"})


# --------------------------------------------------------------------------
# Argumentos inválidos
# --------------------------------------------------------------------------
@pytest.mark.parametrize("formato", ["", "mp3", "VIDEO", None])
def test_formato_invalido(formato, tmp_path):
    with pytest.raises(ValueError):
        crear_opciones(URL, formato=formato, carpeta_salida=tmp_path)


@pytest.mark.parametrize("calidad", ["1080p", "480", "4k", "", None])
def test_calidad_invalida(calidad, tmp_path):
    with pytest.raises(ValueError):
        crear_opciones(URL, calidad=calidad, carpeta_salida=tmp_path)


def test_crear_opciones_rechaza_url_invalida(tmp_path):
    with pytest.raises(URLInvalida):
        crear_opciones("no es una url", carpeta_salida=tmp_path)


# --------------------------------------------------------------------------
# Clasificación de errores
# --------------------------------------------------------------------------
@pytest.mark.parametrize(
    "mensaje, esperado",
    [
        ("ERROR: ffmpeg not found. Please install or provide the path", FFmpegAusente),
        ("ERROR: ffprobe and ffmpeg not found", FFmpegAusente),
        ("ERROR: ffmpeg exited with code 4294967274", ErrorDescarga),
        ("ERROR: Private video. Sign in if you've been granted access", VideoRestringido),
        ("ERROR: Sign in to confirm your age", VideoRestringido),
        ("ERROR: This video is unavailable", VideoRestringido),
        ("ERROR: Video unavailable", VideoRestringido),
        ("ERROR: The uploader has not made this video available in your country", VideoRestringido),
        ("ERROR: unable to download webpage: <urlopen error timed out>", ErrorDeRed),
        ("ERROR: Connection refused", ErrorDeRed),
        ("ERROR: Temporary failure in name resolution", ErrorDeRed),
        ("ERROR: algo totalmente inesperado", ErrorDescarga),
    ],
)
def test_clasificar_error(mensaje, esperado):
    assert isinstance(_clasificar_error(mensaje), esperado)


# --------------------------------------------------------------------------
# descargar() sin red: los errores previos no tocan la red
# --------------------------------------------------------------------------
def test_descargar_url_invalida_no_toca_la_red(sin_red, tmp_path):
    with pytest.raises(URLInvalida):
        descargar("texto que no es url", carpeta_salida=tmp_path)


def test_descargar_sin_ffmpeg_aborta_antes_de_red(monkeypatch, sin_red, tmp_path):
    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: False)
    with pytest.raises(FFmpegAusente):
        descargar(URL, formato="audio", carpeta_salida=tmp_path)
    with pytest.raises(FFmpegAusente):
        descargar(URL, formato="video", calidad="best", carpeta_salida=tmp_path)


def test_ffmpeg_junto_al_ejecutable_se_detecta(monkeypatch, tmp_path):
    import sys

    nombre = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    (tmp_path / nombre).write_bytes(b"")
    monkeypatch.setattr(downloader.config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(downloader.shutil, "which", lambda _nombre: None)
    assert downloader.ruta_ffmpeg_local() == tmp_path / nombre
    assert downloader.ffmpeg_disponible() is True


def test_sin_ffmpeg_ni_en_path_ni_local(monkeypatch, tmp_path):
    monkeypatch.setattr(downloader.config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(downloader.shutil, "which", lambda _nombre: None)
    assert downloader.ruta_ffmpeg_local() is None
    assert downloader.ffmpeg_disponible() is False


def test_descargar_propaga_error_de_red(monkeypatch, tmp_path):
    class YDLFalso:
        def __init__(self, opciones):
            self.opciones = opciones

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            raise downloader.DownloadError("unable to download webpage: timed out")

    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    with pytest.raises(ErrorDeRed):
        descargar(URL, carpeta_salida=tmp_path)


# --------------------------------------------------------------------------
# Fase E: extras de descarga (sin red)
# --------------------------------------------------------------------------
def test_solo_subtitulos(tmp_path):
    opciones = crear_opciones(URL, formato="subtitulos", carpeta_salida=tmp_path)
    assert opciones["skip_download"] is True
    assert opciones["writesubtitles"] is True
    assert opciones["subtitleslangs"] == ["es", "en"]
    assert "format" not in opciones


def test_incrustar_subtitulos_anade_embedsubtitles(tmp_path):
    opciones = crear_opciones(
        URL, subtitulos=True, incrustar_subtitulos=True, carpeta_salida=tmp_path
    )
    assert opciones["embedsubtitles"] is True
    # En solo subtítulos no se incrusta nada
    solo = crear_opciones(
        URL, formato="subtitulos", incrustar_subtitulos=True, carpeta_salida=tmp_path
    )
    assert "embedsubtitles" not in solo


def test_portada_anade_miniatura_y_posprocesador(tmp_path):
    opciones = crear_opciones(URL, portada=True, carpeta_salida=tmp_path)
    assert opciones["writethumbnail"] is True
    assert any(p["key"] == "EmbedThumbnail" for p in opciones["postprocessors"])
    # En audio no aplica
    audio = crear_opciones(
        URL, formato="audio", portada=True, carpeta_salida=tmp_path
    )
    assert "writethumbnail" not in audio
    assert all(p["key"] != "EmbedThumbnail" for p in audio.get("postprocessors", []))


def test_metadatos_anade_ffmpegmetadata(tmp_path):
    opciones = crear_opciones(URL, metadatos=True, carpeta_salida=tmp_path)
    assert {"key": "FFmpegMetadata"} in opciones["postprocessors"]
    solo = crear_opciones(
        URL, formato="subtitulos", metadatos=True, subtitulos_formato="vtt",
        carpeta_salida=tmp_path,
    )
    assert "postprocessors" not in solo


def test_sin_posprocesadores_no_deja_lista_vacia(tmp_path):
    opciones = crear_opciones(URL, carpeta_salida=tmp_path)
    assert "postprocessors" not in opciones


def test_recorte_define_rango_y_keyframes(tmp_path):
    opciones = crear_opciones(
        URL, recorte=("00:10", "01:30"), carpeta_salida=tmp_path
    )
    assert opciones["force_keyframes_at_cuts"] is True
    rangos = opciones["download_ranges"]({}, None)
    assert rangos == [{"start_time": 10, "end_time": 90}]


@pytest.mark.parametrize(
    "recorte, esperado",
    [(("00:10", "01:30"), 10), (("1:00:00", "01:00:05"), 3600), (("30", "60"), 30)],
)
def test_segundos_parsea_formatos(recorte, esperado):
    from app.downloader import _segundos

    assert _segundos(recorte[0]) == esperado


@pytest.mark.parametrize(
    "recorte",
    [("01:00", "00:30"), ("00:10", "00:10"), ("abc", "00:30"), ("00:10", "1:2:3:4")],
)
def test_recorte_invalido(recorte, tmp_path):
    with pytest.raises(ValueError):
        crear_opciones(URL, recorte=recorte, carpeta_salida=tmp_path)


def test_cookies_del_navegador(tmp_path):
    opciones = crear_opciones(URL, cookies="edge", carpeta_salida=tmp_path)
    assert opciones["cookiesfrombrowser"] == ("edge",)
    sin = crear_opciones(URL, cookies="ninguno", carpeta_salida=tmp_path)
    assert "cookiesfrombrowser" not in sin
    with pytest.raises(ValueError):
        crear_opciones(URL, cookies="opera", carpeta_salida=tmp_path)


def test_playlist_desactiva_noplaylist(tmp_path):
    assert crear_opciones(URL, carpeta_salida=tmp_path)["noplaylist"] is True
    con = crear_opciones(URL, noplaylist=False, carpeta_salida=tmp_path)
    assert con["noplaylist"] is False


def test_subtitulos_formato_se_pasa_a_ytdlp(tmp_path):
    opciones = crear_opciones(
        URL, subtitulos=True, subtitulos_formato="vtt", carpeta_salida=tmp_path
    )
    assert opciones["subtitlesformat"] == "vtt/best"
    with pytest.raises(ValueError):
        crear_opciones(URL, subtitulos=True, subtitulos_formato="doc", carpeta_salida=tmp_path)


def test_subtitulos_incluye_automaticos(tmp_path):
    opciones = crear_opciones(URL, subtitulos=True, carpeta_salida=tmp_path)
    assert opciones["writeautomaticsub"] is True
    sin = crear_opciones(
        URL, subtitulos=True, subtitulos_automaticos=False, carpeta_salida=tmp_path
    )
    assert "writeautomaticsub" not in sin


def test_subtitulos_srt_se_convierte_con_ffmpeg(tmp_path):
    opciones = crear_opciones(
        URL, subtitulos=True, subtitulos_formato="srt", carpeta_salida=tmp_path
    )
    assert {"key": "FFmpegSubtitlesConvertor", "format": "srt"} in opciones[
        "postprocessors"
    ]
    for formato in ("vtt", "txt"):
        opciones = crear_opciones(
            URL, subtitulos=True, subtitulos_formato=formato, carpeta_salida=tmp_path
        )
        assert "postprocessors" not in opciones


def test_txt_se_descarga_como_vtt_para_convertir(tmp_path):
    opciones = crear_opciones(
        URL, subtitulos=True, subtitulos_formato="txt", carpeta_salida=tmp_path
    )
    assert opciones["subtitlesformat"] == "vtt/best"


def test_texto_desde_subtitulos_quita_tiempos_y_duplicados():
    vtt = (
        "WEBVTT\n\n"
        "00:00:01.000 --> 00:00:03.000\n"
        "<c>Hola &amp; adiós</c>\n\n"
        "00:00:03.000 --> 00:00:05.000\n"
        "<c>Hola &amp; adiós</c>\n"
        "00:00:05.000 --> 00:00:07.000\n"
        "<c>Segunda línea</c>\n"
    )
    assert downloader._texto_desde_subtitulos(vtt) == "Hola & adiós\nSegunda línea\n"


def test_convertir_subtitulos_a_txt(tmp_path):
    srt = tmp_path / "Video [abc].es.srt"
    srt.write_text(
        "1\n00:00:01,000 --> 00:00:02,000\nHola\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nMundo\n",
        encoding="utf-8",
    )
    info = {"requested_subtitles": {"es": {"filepath": str(srt)}}}
    resultado = downloader._convertir_subtitulos_a_txt(tmp_path, info, None)
    assert resultado == [tmp_path / "Video [abc].es.txt"]
    assert resultado[0].read_text(encoding="utf-8") == "Hola\nMundo\n"
    assert not srt.exists()


def test_obtener_info_incluye_disponibilidad_de_subtitulos(monkeypatch):
    class YDLFalso:
        def __init__(self, opciones):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            return {
                "title": "V",
                "channel": "C",
                "duration": 1,
                "subtitles": {"es": [], "fr": []},
                "automatic_captions": {"en": [], "es-MX": []},
            }

    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    datos = downloader.obtener_info(URL)
    assert datos["subtitulos"] == ["es", "fr"]
    assert datos["automaticos"] == ["en", "es-MX"]


def test_guardar_miniatura_sin_incrustar_conserva_el_archivo(tmp_path):
    opciones = crear_opciones(
        URL, guardar_miniatura=True, portada=False, carpeta_salida=tmp_path
    )
    assert opciones["writethumbnail"] is True
    assert all(p["key"] != "EmbedThumbnail" for p in opciones.get("postprocessors", []))
    conv = [
        p for p in opciones["postprocessors"] if p["key"] == "FFmpegThumbnailsConvertor"
    ]
    assert conv == [
        {"key": "FFmpegThumbnailsConvertor", "format": "png", "when": "before_dl"}
    ]


def test_portada_y_miniatura_no_borra_la_imagen(tmp_path):
    opciones = crear_opciones(
        URL, portada=True, guardar_miniatura=True, carpeta_salida=tmp_path
    )
    embed = [p for p in opciones["postprocessors"] if p["key"] == "EmbedThumbnail"]
    assert embed and embed[0]["already_have_thumbnail"] is True
    claves = [p["key"] for p in opciones["postprocessors"]]
    assert claves.index("FFmpegThumbnailsConvertor") < claves.index("EmbedThumbnail")


def test_portada_sola_puede_borrar_miniatura(tmp_path):
    opciones = crear_opciones(URL, portada=True, carpeta_salida=tmp_path)
    embed = [p for p in opciones["postprocessors"] if p["key"] == "EmbedThumbnail"]
    assert embed and embed[0]["already_have_thumbnail"] is False
    # Sin guardar la miniatura no hace falta convertirla.
    assert all(
        p["key"] != "FFmpegThumbnailsConvertor"
        for p in opciones.get("postprocessors", [])
    )


def test_miniatura_no_aplica_a_audio(tmp_path):
    opciones = crear_opciones(
        URL, formato="audio", guardar_miniatura=True, portada=True, carpeta_salida=tmp_path
    )
    assert "writethumbnail" not in opciones
    assert all(p["key"] != "EmbedThumbnail" for p in opciones.get("postprocessors", []))


def test_es_error_subtitulos():
    assert downloader._es_error_subtitulos(
        "ERROR: Unable to download video subtitles for 'es': HTTP Error 429: Too Many Requests"
    )
    assert downloader._es_error_subtitulos("ERROR: Unable to download subtitles")
    assert not downloader._es_error_subtitulos(
        "ERROR: Unable to download webpage: HTTP Error 429: Too Many Requests"
    )


def _ydl_que_falla(mensaje):
    class YDLFalso:
        def __init__(self, opciones):
            self.opciones = opciones

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            raise downloader.DownloadError(mensaje)

    return YDLFalso


def test_descargar_subs_429_lanza_subtitulos_no_disponibles(monkeypatch, tmp_path):
    mensaje = "ERROR: Unable to download video subtitles for 'es': HTTP Error 429: Too Many Requests"
    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _ydl_que_falla(mensaje))
    with pytest.raises(downloader.SubtitulosNoDisponibles):
        descargar(URL, subtitulos=True, carpeta_salida=tmp_path)


def test_descargar_sin_subtitulos_no_lanza_subtitulos_no_disponibles(monkeypatch, tmp_path):
    mensaje = "ERROR: Unable to download video subtitles for 'es': HTTP Error 429: Too Many Requests"
    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _ydl_que_falla(mensaje))
    with pytest.raises(ErrorDescarga) as exc:
        descargar(URL, subtitulos=False, carpeta_salida=tmp_path)
    assert not isinstance(exc.value, downloader.SubtitulosNoDisponibles)


def test_solo_subtitulos_conserva_error_normal(monkeypatch, tmp_path):
    mensaje = "ERROR: Unable to download video subtitles for 'es': HTTP Error 429: Too Many Requests"
    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", _ydl_que_falla(mensaje))
    with pytest.raises(ErrorDescarga) as exc:
        descargar(URL, formato="subtitulos", carpeta_salida=tmp_path)
    assert not isinstance(exc.value, downloader.SubtitulosNoDisponibles)
