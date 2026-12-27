"""Configuración central: rutas, ajustes por defecto y persistencia.

Los recursos y FFmpeg se buscan junto al ejecutable; los datos del usuario
(configuración, historial, errores y descargas) van fuera de la carpeta de
instalación, en carpetas escribibles por el usuario.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Raíz de la aplicación. Empaquetada con PyInstaller, __file__ vive en la
# carpeta temporal de extracción, así que se usa la carpeta del ejecutable.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent


def _carpeta_datos_usuario() -> Path:
    """Devuelve ``%APPDATA%/DescargadorVideo`` (con alternativa si falta)."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "DescargadorVideo"
    return Path.home() / "AppData" / "Roaming" / "DescargadorVideo"


# Datos de la aplicación: nunca dentro de la carpeta de instalación.
USER_DATA_DIR = _carpeta_datos_usuario()
DOWNLOAD_DIR = Path.home() / "Downloads" / "DescargadorVideo"
SETTINGS_FILE = USER_DATA_DIR / "config.json"
ERROR_LOG = USER_DATA_DIR / "errores.log"

NAVEGADORES_COOKIES = ("chrome", "edge", "firefox")

APP_NAME = "Descargador de video"
APP_VERSION = "0.3.1"

CALIDADES = ("360", "720", "1080", "1440", "2160")

AUDIO_FORMATOS = ("mp3", "m4a", "opus", "wav")
AUDIO_BITRATES = ("128", "192", "320")

# Formatos de subtítulos/transcripción ofrecidos en la interfaz.
# - srt: subtítulos con tiempos, máxima compatibilidad.
# - vtt: subtítulos estándar para web.
# - txt: transcripción en texto plano, sin tiempos.
SUBTITULOS_FORMATOS = ("srt", "vtt", "txt")

# Modelos de faster-whisper para transcribir cuando no hay subtítulos.
MODELOS_TRANSCRIPCION = ("tiny", "base", "small", "medium", "large-v3")

# Ajustes iniciales; se sobrescriben con lo guardado en config.json.
DEFAULT_SETTINGS = {
    "download_dir": str(DOWNLOAD_DIR),
    "mode": "video",  # "video" | "audio" | "subtitulos"
    "video_quality": "1080",
    "subtitulos": False,
    "subtitulos_formato": "srt",
    "transcribir_sin_subtitulos": True,
    "modelo_transcripcion": "base",
    "incrustar_subtitulos": False,
    "portada": False,
    "guardar_miniatura": False,
    "metadatos": False,
    "abrir_al_terminar": False,
    "playlist": False,
    "recortar": False,
    "recorte_inicio": "",
    "recorte_fin": "",
    "cookies": "ninguno",  # "ninguno" | "chrome" | "edge" | "firefox"
    "audio_format": "mp3",
    "audio_bitrate": "192",
    "terminos_aceptados": False,
    # Comprobación silenciosa de nuevas Releases al iniciar.
    "buscar_actualizaciones": True,
}


def ruta_recurso(*partes: str) -> Path:
    """Ruta a un recurso empaquetado (``assets/…``) o del propio proyecto."""
    base = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    return base.joinpath(*partes)


def ensure_dirs() -> None:
    """Crea las carpetas de datos y descargas si no existen.

    Si alguna no se puede crear (permisos, disco lleno), no se interrumpe el
    arranque: los guardados ya toleran fallos y la descarga avisará al usarla.
    """
    for carpeta in (USER_DATA_DIR, DOWNLOAD_DIR):
        try:
            carpeta.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


def _aplicar_ajustes(ajustes: dict, guardado: dict) -> dict:
    """Copia sobre ``ajustes`` los campos válidos de ``guardado``."""
    carpeta = guardado.get("download_dir")
    if isinstance(carpeta, str) and carpeta.strip():
        ajustes["download_dir"] = carpeta.strip()

    if guardado.get("mode") in ("video", "audio", "subtitulos"):
        ajustes["mode"] = guardado["mode"]

    calidad = guardado.get("video_quality")
    if calidad in (*CALIDADES, "best"):
        ajustes["video_quality"] = calidad

    formato_audio = guardado.get("audio_format")
    if formato_audio in AUDIO_FORMATOS:
        ajustes["audio_format"] = formato_audio

    bitrate = guardado.get("audio_bitrate")
    if bitrate in AUDIO_BITRATES:
        ajustes["audio_bitrate"] = bitrate

    formato_subtitulos = guardado.get("subtitulos_formato")
    if formato_subtitulos in SUBTITULOS_FORMATOS:
        ajustes["subtitulos_formato"] = formato_subtitulos

    modelo_transcripcion = guardado.get("modelo_transcripcion")
    if modelo_transcripcion in MODELOS_TRANSCRIPCION:
        ajustes["modelo_transcripcion"] = modelo_transcripcion

    for clave in (
        "subtitulos",
        "transcribir_sin_subtitulos",
        "incrustar_subtitulos",
        "portada",
        "guardar_miniatura",
        "metadatos",
        "abrir_al_terminar",
        "playlist",
        "recortar",
        "terminos_aceptados",
        "buscar_actualizaciones",
    ):
        if isinstance(guardado.get(clave), bool):
            ajustes[clave] = guardado[clave]

    for clave in ("recorte_inicio", "recorte_fin"):
        valor = guardado.get(clave)
        if isinstance(valor, str):
            ajustes[clave] = valor.strip()

    if guardado.get("cookies") in ("ninguno", *NAVEGADORES_COOKIES):
        ajustes["cookies"] = guardado["cookies"]

    return ajustes


def _leer_json(ruta: Path) -> dict | None:
    """Lee un objeto JSON; devuelve ``None`` si no existe, falla o no es objeto."""
    try:
        with ruta.open(encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError):
        return None
    return datos if isinstance(datos, dict) else None


def cargar_configuracion(ruta: Path | None = None) -> dict:
    """Devuelve los ajustes guardados completados con los valores por defecto.

    Si no existe ``config.json`` (sin ruta explícita), usa
    ``config.example.json`` como plantilla. Nunca lanza: archivo ausente, JSON
    dañado, contenido que no es un objeto o campos inesperados se ignoran.
    """
    usar_plantilla = ruta is None
    ruta = ruta or SETTINGS_FILE
    ajustes = dict(DEFAULT_SETTINGS)

    try:
        with ruta.open(encoding="utf-8") as archivo:
            guardado = json.load(archivo)
    except FileNotFoundError:
        if not usar_plantilla:
            return ajustes
        plantilla = _leer_json(ruta_recurso("config.example.json"))
        if plantilla is None:
            return ajustes
        return _aplicar_ajustes(ajustes, plantilla)
    except (OSError, ValueError):
        return ajustes
    if not isinstance(guardado, dict):
        return ajustes
    return _aplicar_ajustes(ajustes, guardado)


def guardar_configuracion(ajustes: dict, ruta: Path | None = None) -> bool:
    """Guarda los ajustes en JSON. Devuelve False si no se pudo escribir.

    Escribe primero un archivo temporal y lo reemplaza al final, para no dejar
    un config.json a medias si algo falla durante la escritura.
    """
    ruta = ruta or SETTINGS_FILE
    temporal = ruta.with_name(ruta.name + ".tmp")
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(ajustes, archivo, ensure_ascii=False, indent=2)
        temporal.replace(ruta)
    except (OSError, TypeError, ValueError):
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    return True
