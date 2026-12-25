"""Pruebas de la transcripción local (sin cargar Whisper real ni usar red)."""

import threading

import pytest

from app import downloader, transcripcion


def test_generar_txt_srt_vtt():
    segmentos = [(0.0, 1.5, "Hola"), (1.5, 3.25, "Mundo")]
    assert transcripcion.generar_txt(segmentos) == "Hola\nMundo\n"
    srt = transcripcion.generar_srt(segmentos)
    assert "1\n00:00:00,000 --> 00:00:01,500\nHola\n" in srt
    assert "2\n00:00:01,500 --> 00:00:03,250\nMundo\n" in srt
    vtt = transcripcion.generar_vtt(segmentos)
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.000 --> 00:00:01.500" in vtt


def test_escribir_transcripcion_txt_srt_vtt(tmp_path):
    segmentos = [(0.0, 1.0, "Hola")]
    for formato in ("txt", "srt", "vtt"):
        ruta = transcripcion.escribir_transcripcion(
            segmentos, tmp_path / f"salida.{formato}", formato
        )
        assert ruta.is_file()
        assert "Hola" in ruta.read_text(encoding="utf-8")
    with pytest.raises(transcripcion.ErrorTranscripcion):
        transcripcion.escribir_transcripcion(segmentos, tmp_path / "x.doc", "doc")


def test_transcribir_archivo_inexistente(tmp_path):
    with pytest.raises(transcripcion.ErrorTranscripcion):
        transcripcion.transcribir(tmp_path / "no_existe.mp3")


def test_transcribir_modelo_invalido(tmp_path):
    archivo = tmp_path / "audio.mp3"
    archivo.write_bytes(b"")
    with pytest.raises(transcripcion.ErrorTranscripcion):
        transcripcion.transcribir(archivo, modelo="inexistente")


def test_transcribir_usa_modelo_y_notifica_progreso(monkeypatch, tmp_path):
    archivo = tmp_path / "audio.mp3"
    archivo.write_bytes(b"")

    class Segmento:
        def __init__(self, inicio, fin, texto):
            self.start, self.end, self.text = inicio, fin, texto

    class ModeloFalso:
        def transcribe(self, ruta, **kwargs):
            assert ruta == str(archivo)
            info = type("Info", (), {"duration": 10.0})()
            return iter([Segmento(0, 5, " Hola "), Segmento(5, 10, "Mundo")]), info

    monkeypatch.setattr(transcripcion, "_cargar_modelo", lambda _n: ModeloFalso())
    progreso = []
    resultado = transcripcion.transcribir(
        archivo, modelo="tiny", al_progreso=progreso.append
    )
    assert resultado == [(0.0, 5.0, "Hola"), (5.0, 10.0, "Mundo")]
    assert progreso == [0.5, 1.0, 1.0]


def test_transcribir_respeta_cancelacion(monkeypatch, tmp_path):
    archivo = tmp_path / "audio.mp3"
    archivo.write_bytes(b"")
    evento = threading.Event()
    evento.set()

    class Segmento:
        start, end, text = 0.0, 1.0, "Hola"

    class ModeloFalso:
        def transcribe(self, ruta, **kwargs):
            info = type("Info", (), {"duration": 1.0})()
            return iter([Segmento()]), info

    monkeypatch.setattr(transcripcion, "_cargar_modelo", lambda _n: ModeloFalso())
    with pytest.raises(transcripcion.TranscripcionCancelada):
        transcripcion.transcribir(archivo, cancelacion=evento)


def test_descargar_transcribe_si_no_hay_subtitulos(monkeypatch, tmp_path):
    video = tmp_path / "Video [abc].mp4"
    video.write_bytes(b"datos")

    class YDLFalso:
        def __init__(self, opciones):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            self.info = {"title": "Video", "id": "abc", "duration": 12}
            return self.info

        def prepare_filename(self, info):
            return str(tmp_path / "Video [abc].mp4")

    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    monkeypatch.setattr(
        downloader.transcripcion,
        "transcribir",
        lambda *a, **k: [(0.0, 2.0, "Hola mundo")],
    )

    ruta = downloader.descargar(
        "https://example.com/v",
        formato="video",
        subtitulos=True,
        subtitulos_formato="txt",
        carpeta_salida=tmp_path,
        transcribir_sin_subtitulos=True,
    )
    assert ruta == video
    transcripcion_txt = tmp_path / "Video [abc].txt"
    assert transcripcion_txt.read_text(encoding="utf-8") == "Hola mundo\n"


def test_descargar_sin_transcribir_no_crea_archivo(monkeypatch, tmp_path):
    video = tmp_path / "Video [abc].mp4"
    video.write_bytes(b"datos")

    class YDLFalso:
        def __init__(self, opciones):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=True):
            return {"title": "Video", "id": "abc", "duration": 12}

        def prepare_filename(self, info):
            return str(tmp_path / "Video [abc].mp4")

    monkeypatch.setattr(downloader, "ffmpeg_disponible", lambda: True)
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", YDLFalso)
    llamadas = []
    monkeypatch.setattr(
        downloader.transcripcion,
        "transcribir",
        lambda *a, **k: llamadas.append(1) or [],
    )

    ruta = downloader.descargar(
        "https://example.com/v",
        formato="video",
        subtitulos=True,
        subtitulos_formato="txt",
        carpeta_salida=tmp_path,
        transcribir_sin_subtitulos=False,
    )
    assert ruta == video
    assert not llamadas
    assert not (tmp_path / "Video [abc].txt").exists()
