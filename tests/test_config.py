"""Pruebas de la lectura y escritura de config.json."""

import json
import os
from pathlib import Path

from app import config


def test_sin_archivo_usa_defaults(tmp_path):
    assert config.cargar_configuracion(tmp_path / "no_existe.json") == config.DEFAULT_SETTINGS


def test_json_danado_usa_defaults(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text("{ esto no es json", encoding="utf-8")
    assert config.cargar_configuracion(ruta) == config.DEFAULT_SETTINGS


def test_raiz_que_no_es_objeto(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text("[1, 2, 3]", encoding="utf-8")
    assert config.cargar_configuracion(ruta) == config.DEFAULT_SETTINGS


def test_campos_con_tipos_o_valores_invalidos(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text(
        json.dumps(
            {
                "download_dir": 123,
                "mode": "otro",
                "video_quality": "9999",
                "audio_format": "ogg",
            }
        ),
        encoding="utf-8",
    )
    assert config.cargar_configuracion(ruta) == config.DEFAULT_SETTINGS


def test_se_conservan_solo_los_campos_validos(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text(
        json.dumps({"video_quality": "1440", "mode": "audio", "download_dir": 5}),
        encoding="utf-8",
    )
    ajustes = config.cargar_configuracion(ruta)
    assert ajustes["video_quality"] == "1440"
    assert ajustes["mode"] == "audio"
    assert ajustes["download_dir"] == config.DEFAULT_SETTINGS["download_dir"]


def test_booleanos_y_audio_se_conservan(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text(
        json.dumps(
            {
                "subtitulos": True,
                "abrir_al_terminar": True,
                "guardar_miniatura": True,
                "recortar": True,
                "audio_format": "m4a",
                "audio_bitrate": "320",
                "video_quality": "best",
            }
        ),
        encoding="utf-8",
    )
    ajustes = config.cargar_configuracion(ruta)
    assert ajustes["subtitulos"] is True
    assert ajustes["abrir_al_terminar"] is True
    assert ajustes["guardar_miniatura"] is True
    assert ajustes["recortar"] is True
    assert ajustes["audio_format"] == "m4a"
    assert ajustes["audio_bitrate"] == "320"
    assert ajustes["video_quality"] == "best"


def test_booleanos_con_tipo_invalido_se_ignoran(tmp_path):
    ruta = tmp_path / "config.json"
    ruta.write_text(
        json.dumps({"subtitulos": "si", "abrir_al_terminar": 1, "audio_bitrate": "999"}),
        encoding="utf-8",
    )
    ajustes = config.cargar_configuracion(ruta)
    assert ajustes["subtitulos"] is config.DEFAULT_SETTINGS["subtitulos"]
    assert ajustes["abrir_al_terminar"] is False
    assert ajustes["audio_bitrate"] == config.DEFAULT_SETTINGS["audio_bitrate"]


def test_guardar_y_cargar_conserva_valores(tmp_path):
    ruta = tmp_path / "config.json"
    datos = dict(config.DEFAULT_SETTINGS)
    datos["download_dir"] = str(tmp_path / "videos")
    datos["video_quality"] = "720"
    datos["mode"] = "audio"

    assert config.guardar_configuracion(datos, ruta) is True
    assert config.cargar_configuracion(ruta) == datos


def test_guardar_no_deja_temporales(tmp_path):
    ruta = tmp_path / "config.json"
    assert config.guardar_configuracion(dict(config.DEFAULT_SETTINGS), ruta) is True
    assert [p.name for p in tmp_path.iterdir()] == ["config.json"]


def test_guardar_falla_sin_lanzar_si_la_ruta_es_un_directorio(tmp_path):
    # Reemplazar el archivo por un directorio falla; debe devolver False.
    assert config.guardar_configuracion({"a": 1}, tmp_path) is False


def test_guardar_falla_sin_lanzar_si_no_es_serializable(tmp_path):
    ruta = tmp_path / "config.json"
    assert config.guardar_configuracion({"objeto": {1, 2}}, ruta) is False
    assert not ruta.exists()
    assert not (tmp_path / "config.json.tmp").exists()


def test_datos_de_usuario_fuera_de_la_carpeta_de_la_app():
    assert config.USER_DATA_DIR.name == "DescargadorVideo"
    if os.environ.get("APPDATA"):
        assert config.USER_DATA_DIR == Path(os.environ["APPDATA"]) / "DescargadorVideo"
    assert config.SETTINGS_FILE == config.USER_DATA_DIR / "config.json"
    assert config.ERROR_LOG == config.USER_DATA_DIR / "errores.log"
    assert config.DOWNLOAD_DIR == Path.home() / "Downloads" / "DescargadorVideo"
    assert config.USER_DATA_DIR != config.BASE_DIR
    assert config.DOWNLOAD_DIR != config.BASE_DIR / "downloads"


def test_ensure_dirs_crea_carpetas(monkeypatch, tmp_path):
    datos = tmp_path / "datos"
    descargas = tmp_path / "descargas"
    monkeypatch.setattr(config, "USER_DATA_DIR", datos)
    monkeypatch.setattr(config, "DOWNLOAD_DIR", descargas)
    config.ensure_dirs()
    assert datos.is_dir()
    assert descargas.is_dir()


def test_ensure_dirs_no_falla_si_no_puede_crear(monkeypatch, tmp_path):
    archivo = tmp_path / "archivo"
    archivo.write_text("no es una carpeta", encoding="utf-8")
    monkeypatch.setattr(config, "USER_DATA_DIR", archivo / "datos")
    monkeypatch.setattr(config, "DOWNLOAD_DIR", archivo / "descargas")
    config.ensure_dirs()


def test_sin_config_usa_plantilla_como_base(monkeypatch, tmp_path):
    plantilla = tmp_path / "config.example.json"
    plantilla.write_text(
        json.dumps({"download_dir": "", "video_quality": "720", "mode": "audio"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "ruta_recurso", lambda *partes: plantilla)
    ajustes = config.cargar_configuracion()
    assert ajustes["video_quality"] == "720"
    assert ajustes["mode"] == "audio"
    assert ajustes["download_dir"] == config.DEFAULT_SETTINGS["download_dir"]


def test_sin_config_ni_plantilla_usa_defaults(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "ruta_recurso", lambda *partes: tmp_path / "no_existe.json")
    assert config.cargar_configuracion() == config.DEFAULT_SETTINGS


def test_plantilla_de_ejemplo_es_valida_y_completa():
    ruta = Path(__file__).resolve().parent.parent / "config.example.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert set(datos) == set(config.DEFAULT_SETTINGS)
    assert datos["download_dir"] == ""


def test_subtitulos_desactivados_por_defecto():
    assert config.DEFAULT_SETTINGS["subtitulos"] is False
    plantilla = Path(__file__).resolve().parent.parent / "config.example.json"
    datos = json.loads(plantilla.read_text(encoding="utf-8"))
    assert datos["subtitulos"] is False
