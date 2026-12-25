"""Transcripción local de audio con faster-whisper (Whisper en CPU/GPU).

Se usa como respaldo cuando el video no trae subtítulos en la plataforma
(TikTok, Instagram, X, etc.). No descarga nada por sí mismo: recibe la ruta de
un audio o video y devuelve los segmentos con tiempos.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

MODELOS_TRANSCRIPCION = ("tiny", "base", "small", "medium", "large-v3")
MODELO_POR_DEFECTO = "base"

# Los modelos se cargan una vez por proceso para no releerlos en cada descarga.
_MODELOS_CARGADOS: dict[str, object] = {}


class ErrorTranscripcion(Exception):
    """No se pudo transcribir (dependencia ausente, modelo o audio inválido)."""


class TranscripcionCancelada(Exception):
    """El usuario canceló durante la transcripción."""


def _segundos_a_tiempo(segundos: float, separador: str = ",") -> str:
    total_ms = max(0, int(round(segundos * 1000)))
    horas, resto = divmod(total_ms, 3_600_000)
    minutos, resto = divmod(resto, 60_000)
    segs, ms = divmod(resto, 1000)
    return f"{horas:02d}:{minutos:02d}:{segs:02d}{separador}{ms:03d}"


def generar_txt(segmentos: list[tuple[float, float, str]]) -> str:
    """Texto plano sin tiempos: una línea por segmento."""
    return "\n".join(texto for _inicio, _fin, texto in segmentos) + (
        "\n" if segmentos else ""
    )


def generar_srt(segmentos: list[tuple[float, float, str]]) -> str:
    bloques = []
    for numero, (inicio, fin, texto) in enumerate(segmentos, start=1):
        bloques.append(
            f"{numero}\n"
            f"{_segundos_a_tiempo(inicio)} --> {_segundos_a_tiempo(fin)}\n"
            f"{texto}\n"
        )
    return "\n".join(bloques)


def generar_vtt(segmentos: list[tuple[float, float, str]]) -> str:
    lineas = ["WEBVTT", ""]
    for inicio, fin, texto in segmentos:
        lineas.append(
            f"{_segundos_a_tiempo(inicio, '.')} --> "
            f"{_segundos_a_tiempo(fin, '.')}"
        )
        lineas.append(texto)
        lineas.append("")
    return "\n".join(lineas)


def escribir_transcripcion(
    segmentos: list[tuple[float, float, str]], ruta: Path, formato: str
) -> Path:
    """Guarda los segmentos en ``ruta`` como txt, srt o vtt."""
    generadores = {"txt": generar_txt, "srt": generar_srt, "vtt": generar_vtt}
    generador = generadores.get(formato)
    if generador is None:
        raise ErrorTranscripcion(f"Formato de transcripción no soportado: {formato!r}")
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(generador(segmentos), encoding="utf-8")
    return ruta


def _cargar_modelo(nombre: str):
    if nombre not in MODELOS_TRANSCRIPCION:
        raise ErrorTranscripcion(f"Modelo de Whisper no soportado: {nombre!r}")
    if nombre in _MODELOS_CARGADOS:
        return _MODELOS_CARGADOS[nombre]
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise ErrorTranscripcion(
            "faster-whisper no está instalado; no se puede transcribir el audio."
        ) from exc
    try:
        modelo = WhisperModel(nombre, device="cpu", compute_type="int8")
    except Exception as exc:
        raise ErrorTranscripcion(
            f"No se pudo cargar el modelo de Whisper «{nombre}» "
            f"(la primera vez se descarga y necesita internet): {exc}"
        ) from exc
    _MODELOS_CARGADOS[nombre] = modelo
    return modelo


def transcribir(
    archivo: str | Path,
    modelo: str = MODELO_POR_DEFECTO,
    al_progreso: Callable[[float], None] | None = None,
    cancelacion: threading.Event | None = None,
    duracion: float | None = None,
) -> list[tuple[float, float, str]]:
    """Transcribe ``archivo`` (audio o video) y devuelve ``(inicio, fin, texto)``.

    ``al_progreso`` recibe un valor entre 0 y 1. Si ``cancelacion`` se activa,
    lanza ``TranscripcionCancelada``.
    """
    if not Path(archivo).is_file():
        raise ErrorTranscripcion(f"No se encontró el archivo a transcribir: {archivo}")
    modelo_obj = _cargar_modelo(modelo)
    try:
        segmentos, info = modelo_obj.transcribe(
            str(archivo),
            beam_size=1,
            vad_filter=False,
        )
    except Exception as exc:
        raise ErrorTranscripcion(f"Falló la transcripción del audio: {exc}") from exc

    duracion_total = float(duracion or getattr(info, "duration", 0) or 0)
    resultado: list[tuple[float, float, str]] = []
    for segmento in segmentos:
        if cancelacion is not None and cancelacion.is_set():
            raise TranscripcionCancelada("Transcripción cancelada por el usuario.")
        texto = segmento.text.strip()
        if texto:
            resultado.append((float(segmento.start), float(segmento.end), texto))
        if al_progreso is not None and duracion_total > 0:
            try:
                al_progreso(min(max(float(segmento.end) / duracion_total, 0.0), 1.0))
            except Exception:
                pass
    if cancelacion is not None and cancelacion.is_set():
        raise TranscripcionCancelada("Transcripción cancelada por el usuario.")
    if al_progreso is not None:
        try:
            al_progreso(1.0)
        except Exception:
            pass
    return resultado
