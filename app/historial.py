"""Historial persistente de descargas (``historial.json``).

Tolerante a fallos igual que ``config.json``: archivo ausente o dañado se
trata como historial vacío y los guardados fallidos no lanzan.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from app import config

HISTORIAL_FILE = config.USER_DATA_DIR / "historial.json"
MAX_ENTRADAS = 50


def ruta_historial() -> Path:
    return HISTORIAL_FILE


def cargar_historial(ruta: Path | None = None) -> list[dict]:
    """Devuelve la lista de entradas válidas, de la más reciente a la más vieja."""
    ruta = ruta or ruta_historial()
    try:
        with ruta.open(encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError):
        return []
    if not isinstance(datos, list):
        return []
    entradas = []
    for item in datos:
        if isinstance(item, dict) and isinstance(item.get("url"), str):
            entradas.append(item)
    return entradas[:MAX_ENTRADAS]


def guardar_historial(entradas: list[dict], ruta: Path | None = None) -> bool:
    """Guarda el historial de forma atómica. Devuelve False si no pudo."""
    ruta = ruta or ruta_historial()
    temporal = ruta.with_name(ruta.name + ".tmp")
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump(entradas[:MAX_ENTRADAS], archivo, ensure_ascii=False, indent=2)
        os.replace(temporal, ruta)
    except (OSError, TypeError, ValueError):
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    return True


def agregar_entrada(entrada: dict, ruta: Path | None = None) -> list[dict]:
    """Añade una descarga al principio y recorta al máximo permitido."""
    ruta = ruta or ruta_historial()
    entradas = [entrada, *cargar_historial(ruta)][:MAX_ENTRADAS]
    guardar_historial(entradas, ruta)
    return entradas


def quitar_entrada(indice: int, ruta: Path | None = None) -> list[dict]:
    """Elimina la entrada en ``indice`` (0 = más reciente)."""
    ruta = ruta or ruta_historial()
    entradas = cargar_historial(ruta)
    if 0 <= indice < len(entradas):
        entradas.pop(indice)
        guardar_historial(entradas, ruta)
    return entradas


def limpiar_historial(ruta: Path | None = None) -> list[dict]:
    """Vacía todo el historial y guarda la lista vacía."""
    ruta = ruta or ruta_historial()
    guardar_historial([], ruta)
    return []


def entrada_desde_descarga(
    url: str, formato: str, ruta: Path, titulo: str = ""
) -> dict:
    """Construye una entrada de historial para una descarga completada."""
    return {
        "url": url,
        "titulo": titulo,
        "ruta": str(ruta),
        "formato": formato,
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "estado": "completado",
    }
