"""Pruebas de las acciones 'Reproducir' e 'Ir al video descargado' sin abrir nada."""

from datetime import date
from pathlib import Path

import app.ui as ui


def test_abrir_archivo_windows_sin_vlc(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "win32")
    monkeypatch.setattr(ui, "buscar_vlc", lambda: None)
    abiertos = []
    monkeypatch.setattr(ui.os, "startfile", abiertos.append, raising=False)
    ruta = tmp_path / "video.mp4"
    ruta.write_bytes(b"")
    ui.abrir_archivo(ruta)
    assert abiertos == [str(ruta)]


def test_abrir_archivo_windows_prefiere_vlc(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "win32")
    vlc = tmp_path / "vlc.exe"
    vlc.write_bytes(b"")
    monkeypatch.setattr(ui, "buscar_vlc", lambda: vlc)
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    abiertos = []
    monkeypatch.setattr(ui.os, "startfile", abiertos.append, raising=False)
    ruta = tmp_path / "video.mp4"
    ruta.write_bytes(b"")
    ui.abrir_archivo(ruta)
    assert llamadas == [[str(vlc), str(ruta)]]
    assert abiertos == []


def test_abrir_archivo_no_multimedia_usa_sistema(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "win32")
    monkeypatch.setattr(ui, "buscar_vlc", lambda: tmp_path / "vlc.exe")
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    abiertos = []
    monkeypatch.setattr(ui.os, "startfile", abiertos.append, raising=False)
    ruta = tmp_path / "subtitulos.srt"
    ruta.write_bytes(b"")
    ui.abrir_archivo(ruta)
    assert llamadas == []
    assert abiertos == [str(ruta)]


def test_buscar_vlc_encuentra_ruta_instalada(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "win32")
    vlc = tmp_path / "VideoLAN" / "VLC" / "vlc.exe"
    vlc.parent.mkdir(parents=True)
    vlc.write_bytes(b"")
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(ui.shutil, "which", lambda _nombre: None)
    assert ui.buscar_vlc() == vlc


def test_abrir_archivo_linux(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "linux")
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    ruta = tmp_path / "video.mp4"
    ui.abrir_archivo(ruta)
    assert llamadas == [["xdg-open", str(ruta)]]


def test_mostrar_en_carpeta_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "win32")
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    ruta = tmp_path / "video.mp4"
    ui.mostrar_en_carpeta(ruta)
    assert llamadas == [["explorer", "/select,", str(ruta)]]


def test_mostrar_en_carpeta_mac(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "darwin")
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    ruta = tmp_path / "video.mp4"
    ui.mostrar_en_carpeta(ruta)
    assert llamadas == [["open", "-R", str(ruta)]]


def test_mostrar_en_carpeta_linux(monkeypatch, tmp_path):
    monkeypatch.setattr(ui.sys, "platform", "linux")
    llamadas = []
    monkeypatch.setattr(ui.subprocess, "Popen", lambda args, *a, **k: llamadas.append(args))
    ruta = tmp_path / "video.mp4"
    ui.mostrar_en_carpeta(ruta)
    assert llamadas == [["xdg-open", str(tmp_path)]]


def test_resumen_subtitulos():
    assert ui.resumen_subtitulos({}) == "Sin subtítulos ni transcripción en es/en"
    assert "disponibles: es (manuales)" in ui.resumen_subtitulos(
        {"subtitulos": ["es", "fr"]}
    )
    assert "transcripción automática: en" in ui.resumen_subtitulos(
        {"automaticos": ["en-US", "de"]}
    )
    texto = ui.resumen_subtitulos(
        {"subtitulos": ["es"], "automaticos": ["es", "en"]}
    )
    assert "manuales: es" in texto and "automáticos: es, en" in texto


def test_accion_sin_descarga_no_hace_nada(monkeypatch):
    """La lógica de la ventana no intenta abrir nada si no hay archivo."""
    # _abrir_descarga solo usa self.ultima_descarga y self.raiz si hay error.
    class Falsa:
        ultima_descarga = None
        raiz = None

    llamadas = []
    ui.Aplicacion._abrir_descarga(Falsa(), llamadas.append)
    assert llamadas == []


def test_etiqueta_fecha_historial():
    hoy = date(2026, 12, 20)
    assert ui._etiqueta_fecha("2026-12-20T12:00:00", hoy=hoy) == "Hoy"
    assert ui._etiqueta_fecha("2026-12-19T23:59:00", hoy=hoy) == "Ayer"
    assert ui._etiqueta_fecha("2026-11-05T08:15:00", hoy=hoy) == "5 nov 2026"
    assert ui._etiqueta_fecha("no-es-fecha", hoy=hoy) == "Sin fecha"


def test_filtrar_y_agrupar_historial_conserva_indices():
    hoy = date(2026, 12, 20)
    entradas = [
        {"titulo": "Tutorial Python", "url": "https://a", "ruta": "C:/v/py.mp4", "formato": "video", "fecha": "2026-12-20T10:00:00"},
        {"titulo": "Podcast", "url": "https://b", "ruta": "C:/v/pod.mp3", "formato": "audio", "fecha": "2026-12-19T18:30:00"},
        {"titulo": "Curso Python", "url": "https://c", "ruta": "C:/v/curso.mp4", "formato": "video", "fecha": "2026-12-19T09:00:00"},
    ]
    filtradas = ui._filtrar_historial(entradas, "python")
    assert [idx for idx, _ in filtradas] == [0, 2]
    grupos = ui._agrupar_historial(filtradas, hoy=hoy)
    assert [(etq, [idx for idx, _ in items]) for etq, items in grupos] == [
        ("Hoy", [0]),
        ("Ayer", [2]),
    ]


def test_etiqueta_menu_historial_recorta_texto_largo():
    assert ui._etiqueta_menu_historial({"titulo": "Corto"}) == "Corto"
    largo = "Un título sumamente largo que supera el límite permitido en el menú"
    recortado = ui._etiqueta_menu_historial({"titulo": largo}, limite=20)
    assert recortado.endswith("…")
    assert len(recortado) <= 20


def test_etiqueta_descarga_sin_subtitulos():
    assert ui.etiqueta_descarga_sin_subtitulos("video") == "Descargar solo el video"
    assert ui.etiqueta_descarga_sin_subtitulos("audio") == "Descargar solo el audio"


def test_motivo_subtitulos_no_disponibles():
    motivo_429 = ui.motivo_subtitulos_no_disponibles(
        "ERROR: Unable to download video subtitles for 'es': HTTP Error 429: Too Many Requests"
    )
    assert "429" in motivo_429
    assert "FFmpeg" in ui.motivo_subtitulos_no_disponibles("ffmpeg not found")
    generico = ui.motivo_subtitulos_no_disponibles("Unable to download video subtitles")
    assert "subtítulos" in generico
