"""Núcleo de descarga basado en yt-dlp, independiente de la interfaz.

Expone dos piezas:
- ``crear_opciones``: construye el diccionario de opciones de ``YoutubeDL``.
- ``descargar``: ejecuta la descarga y devuelve la ruta final del archivo.

Los errores se traducen a excepciones propias para que la interfaz (y las
pruebas) puedan distinguir URL inválida, FFmpeg ausente, video restringido y
fallos de red sin inspeccionar mensajes de yt-dlp.
"""

from __future__ import annotations

import glob
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import yt_dlp
from yt_dlp.utils import DownloadError

from app import config, transcripcion
from app.config import (
    AUDIO_BITRATES,
    AUDIO_FORMATOS,
    CALIDADES,
    DOWNLOAD_DIR,
    SUBTITULOS_FORMATOS,
)

# Altura numérica de cada calidad ofrecida por la interfaz.
ALTURAS = {calidad: int(calidad) for calidad in CALIDADES}

FORMATOS = ("video", "audio", "subtitulos")

SUBTITULOS_IDIOMAS = ("es", "en")

NAVEGADORES_COOKIES = ("chrome", "edge", "firefox")


# --------------------------------------------------------------------------
# Errores
# --------------------------------------------------------------------------
class ErrorDescarga(Exception):
    """Base de todos los errores controlados de la descarga."""


class URLInvalida(ErrorDescarga):
    """La URL no es http(s) o no tiene dominio."""


class FFmpegAusente(ErrorDescarga):
    """FFmpeg no está en el PATH: no hay MP3 ni unión de video+audio."""


class SubtitulosNoDisponibles(ErrorDescarga):
    """Falló la descarga o conversión de subtítulos; el video puede bajarse solo."""


class VideoRestringido(ErrorDescarga):
    """El video es privado, de pago, geobloqueado o no existe."""


class ErrorDeRed(ErrorDescarga):
    """No se pudo conectar con el sitio."""


class DescargaCancelada(ErrorDescarga):
    """El usuario canceló la descarga en curso."""


class TranscripcionFallida(ErrorDescarga):
    """No se pudo transcribir el audio cuando no había subtítulos."""


class EspacioInsuficiente(ErrorDescarga):
    """No hay espacio libre en disco para completar la descarga o el procesado."""


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------
def url_valida(url: str) -> bool:
    """True si la cadena es una URL http(s) con dominio."""
    if not url or not url.strip():
        return False
    partes = urlparse(url.strip())
    return partes.scheme in ("http", "https") and bool(partes.netloc)


def ruta_ffmpeg_local() -> Path | None:
    """Busca ffmpeg junto al ejecutable/proyecto o en su subcarpeta ``bin``."""
    nombre = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    for carpeta in (config.BASE_DIR, config.BASE_DIR / "bin"):
        candidato = carpeta / nombre
        if candidato.is_file():
            return candidato
    return None


def ffmpeg_disponible() -> bool:
    """True si ``ffmpeg`` está en el PATH o junto al ejecutable."""
    return shutil.which("ffmpeg") is not None or ruta_ffmpeg_local() is not None


def _formato_video(altura: int | None) -> str:
    """Selector de formato para MP4 compatible (H.264 + AAC como preferencia).

    Orden de preferencia:
    1. H.264 (avc1) + audio AAC (m4a): se reproduce en cualquier reproductor.
    2. Mejor video a esa altura + audio AAC (1440/2160 no tienen H.264).
    3. Mejor video + mejor audio (último recurso si no hay AAC).
    4. Mejor archivo único (progresivo) a esa altura.
    """
    filtro = f"[height<={altura}]" if altura is not None else ""
    return (
        f"bestvideo{filtro}[vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        f"bestvideo{filtro}+bestaudio[acodec^=mp4a]/"
        f"bestvideo{filtro}+bestaudio/"
        f"best{filtro}"
    )


def _crear_hook_progreso(al_progreso: Callable[[dict], None] | None):
    """Envuelve el callback del usuario para no romper la descarga si falla."""
    if al_progreso is None:
        return None

    def hook(estado: dict) -> None:
        try:
            al_progreso(estado)
        except Exception:  # un fallo en la UI nunca debe abortar la descarga
            pass

    return hook


# --------------------------------------------------------------------------
# Opciones
# --------------------------------------------------------------------------
def _segundos(texto: str) -> int:
    """Convierte ``mm:ss`` o ``hh:mm:ss`` (o segundos sueltos) a segundos."""
    partes = texto.strip().split(":")
    if not 1 <= len(partes) <= 3 or any(not p.isdigit() for p in partes):
        raise ValueError(f"Tiempo inválido: {texto!r} (usa mm:ss o hh:mm:ss)")
    valores = [int(p) for p in partes]
    if len(valores) == 3:
        return valores[0] * 3600 + valores[1] * 60 + valores[2]
    if len(valores) == 2:
        return valores[0] * 60 + valores[1]
    return valores[0]


def _validar_recorte(recorte: tuple[str, str]) -> None:
    inicio, fin = recorte
    if _segundos(inicio) >= _segundos(fin):
        raise ValueError("El inicio del recorte debe ser anterior al fin.")


def _crear_rango(recorte: tuple[str, str]):
    """Devuelve la función ``download_ranges`` que espera yt-dlp."""
    inicio, fin = _segundos(recorte[0]), _segundos(recorte[1])

    def rango(_info: dict, _ydl) -> list[dict]:
        return [{"start_time": inicio, "end_time": fin}]

    return rango


def _crear_hook_cancelacion(cancelacion: threading.Event | None):
    """Devuelve un hook que aborta la descarga si el evento está activo."""
    if cancelacion is None:
        return None

    def hook(_estado: dict) -> None:
        if cancelacion.is_set():
            raise DescargaCancelada("Descarga cancelada por el usuario.")

    return hook


# --------------------------------------------------------------------------
# Espacio en disco y posprocesado con FFmpeg (progreso y cancelación)
# --------------------------------------------------------------------------
# Holgura que se exige libre además de lo que falta por escribir.
MARGEN_ESPACIO = 100 * 1024 * 1024  # 100 MiB
_INTERVALO_ESPACIO = 1.0
_CANDADO_FFMPEG = threading.Lock()


def _formatear_tamano(cantidad: float) -> str:
    valor = float(cantidad)
    for unidad in ("B", "KiB", "MiB", "GiB", "TiB"):
        if valor < 1024 or unidad == "TiB":
            return f"{valor:.1f} {unidad}"
        valor /= 1024
    return f"{valor:.1f} TiB"


def _segundos_ffmpeg(bloque: dict) -> float | None:
    """Lee el tiempo procesado de un bloque ``-progress`` de FFmpeg."""
    for clave in ("out_time_us", "out_time_ms"):
        valor = bloque.get(clave)
        if valor and valor != "N/A":
            try:
                return int(valor) / 1_000_000
            except ValueError:
                pass
    texto = bloque.get("out_time")
    if texto and texto != "N/A":
        try:
            horas, minutos, segundos = str(texto).split(":")
            return int(horas) * 3600 + int(minutos) * 60 + float(segundos)
        except (ValueError, AttributeError):
            return None
    return None


def _velocidad_ffmpeg(texto: object) -> float | None:
    if not texto or texto == "N/A":
        return None
    try:
        return float(str(texto).rstrip("x"))
    except ValueError:
        return None


class _SeguimientoFFmpeg:
    """Recibe el ciclo de vida de los posprocesadores y el progreso de FFmpeg.

    Los estados se envían por ``al_progreso`` con ``status="postprocessing"``:
    ``fase="inicio"`` al empezar cada posprocesador, ``fase="progreso"`` con
    ``percent``/``out_time``/``speed``/``eta`` mientras FFmpeg trabaja y
    ``fase="fin"`` al terminar.
    """

    def __init__(
        self,
        al_progreso: Callable[[dict], None] | None = None,
        cancelacion: threading.Event | None = None,
        duracion_recorte: float | None = None,
    ) -> None:
        self.al_progreso = al_progreso
        self.cancelacion = cancelacion
        self.duracion_recorte = duracion_recorte
        self.postprocesador: str | None = None
        self.duracion: float | None = None
        self._candado = threading.Lock()

    def cancelado(self) -> bool:
        return self.cancelacion is not None and self.cancelacion.is_set()

    def _emitir(self, estado: dict) -> None:
        if self.al_progreso is None:
            return
        try:
            self.al_progreso(estado)
        except Exception:  # un fallo en la UI nunca debe abortar la descarga
            pass

    def _comprobar_espacio_union(self, info: dict) -> None:
        archivos = info.get("__files_to_merge") or []
        tamano = 0
        for archivo in archivos:
            try:
                tamano += os.path.getsize(archivo)
            except (OSError, TypeError):
                pass
        if tamano <= 0:
            return
        destino = info.get("filepath") or (archivos[0] if archivos else None)
        if not destino:
            return
        carpeta = Path(destino).parent
        try:
            libre = shutil.disk_usage(carpeta).free
        except OSError:
            return
        if libre < tamano + MARGEN_ESPACIO:
            raise EspacioInsuficiente(
                "No hay espacio suficiente para unir video y audio: se necesitan "
                f"~{_formatear_tamano(tamano + MARGEN_ESPACIO)} y quedan "
                f"{_formatear_tamano(libre)} libres en {carpeta}."
            )

    def al_postprocesar(self, estado: dict) -> None:
        """Hook de ``postprocessor_hooks`` de yt-dlp."""
        tipo = estado.get("status")
        nombre = str(estado.get("postprocessor") or "")
        if tipo == "started":
            if self.cancelado():
                raise DescargaCancelada("Descarga cancelada por el usuario.")
            info = estado.get("info_dict") or {}
            duracion = info.get("duration")
            if not isinstance(duracion, (int, float)) or duracion <= 0:
                duracion = None
            if self.duracion_recorte:
                duracion = self.duracion_recorte
            if nombre == "Merger":
                self._comprobar_espacio_union(info)
            with self._candado:
                self.postprocesador = nombre
                self.duracion = duracion
            self._emitir(
                {
                    "status": "postprocessing",
                    "postprocessor": nombre,
                    "fase": "inicio",
                    "duracion": duracion,
                }
            )
        elif tipo == "finished":
            with self._candado:
                self.postprocesador = None
                self.duracion = None
            self._emitir(
                {
                    "status": "postprocessing",
                    "postprocessor": nombre,
                    "fase": "fin",
                }
            )

    def procesar_bloque_ffmpeg(self, bloque: dict) -> None:
        """Convierte un bloque ``key=value`` de ``ffmpeg -progress`` en estado."""
        if self.cancelado():
            return
        salida = _segundos_ffmpeg(bloque)
        velocidad = _velocidad_ffmpeg(bloque.get("speed"))
        with self._candado:
            nombre = self.postprocesador or ""
            duracion = self.duracion
        estado: dict = {
            "status": "postprocessing",
            "postprocessor": nombre,
            "fase": "progreso",
            "out_time": salida,
        }
        if velocidad is not None:
            estado["speed"] = velocidad
        if salida is not None and duracion:
            estado["duracion"] = duracion
            estado["percent"] = max(0.0, min(100.0, salida * 100.0 / duracion))
            if velocidad:
                estado["eta"] = max(0.0, (duracion - salida) / velocidad)
        self._emitir(estado)


def _es_orden_ffmpeg(cmd: object) -> bool:
    try:
        nombre = Path(str(cmd[0])).name.lower()  # type: ignore[index]
    except (TypeError, IndexError, KeyError):
        return False
    return nombre.startswith("ffmpeg")


def _terminar_proceso(proceso) -> None:
    try:
        proceso.kill()
    except OSError:
        pass
    try:
        proceso.wait(timeout=5)
    except Exception:
        pass


def _cerrar_tuberias(proceso) -> None:
    for flujo in (proceso.stdin, proceso.stdout, proceso.stderr):
        try:
            if flujo is not None:
                flujo.close()
        except OSError:
            pass


def _borrar_salida_incompleta(cmd: list) -> None:
    """Elimina el archivo a medio escribir cuando se cancela FFmpeg."""
    if not cmd:
        return
    try:
        salida = Path(str(cmd[-1]))
        if salida.is_file():
            salida.unlink()
    except OSError:
        pass


def _ejecutar_ffmpeg_con_progreso(
    popen_original,
    cmd: list,
    seguimiento: _SeguimientoFFmpeg,
    *,
    timeout: float | None = None,
    **kwargs,
) -> tuple[str, str, int]:
    """Ejecuta FFmpeg como yt-dlp pero leyendo ``-progress pipe:1``.

    Permite mostrar el avance real del posprocesado y matar el proceso si el
    usuario cancela. Devuelve ``(stdout, stderr, returncode)`` igual que
    ``Popen.run``.
    """
    comando = [cmd[0], "-progress", "pipe:1", "-nostats", *cmd[1:]]
    proceso = popen_original(comando, **kwargs)
    if proceso.stdin is not None:
        try:
            proceso.stdin.close()
        except OSError:
            pass
    salida_lineas: list[str] = []
    error_lineas: list[str] = []

    def a_texto(dato) -> str:
        if isinstance(dato, bytes):
            return dato.decode("utf-8", "replace")
        return str(dato)

    def leer_salida() -> None:
        bloque: dict = {}
        try:
            for linea in proceso.stdout:
                texto = a_texto(linea)
                salida_lineas.append(texto)
                limpia = texto.strip()
                if "=" not in limpia:
                    continue
                clave, valor = limpia.split("=", 1)
                clave = clave.strip()
                bloque[clave] = valor.strip()
                if clave == "progress":
                    seguimiento.procesar_bloque_ffmpeg(bloque)
                    bloque = {}
        except (OSError, ValueError):
            pass

    def leer_error() -> None:
        try:
            for linea in proceso.stderr:
                error_lineas.append(a_texto(linea))
        except (OSError, ValueError):
            pass

    hilos: list[threading.Thread] = []
    if proceso.stdout is not None:
        hilo = threading.Thread(target=leer_salida, daemon=True)
        hilo.start()
        hilos.append(hilo)
    if proceso.stderr is not None:
        hilo = threading.Thread(target=leer_error, daemon=True)
        hilo.start()
        hilos.append(hilo)

    inicio = time.monotonic()
    cancelada = False
    while True:
        if seguimiento.cancelado():
            cancelada = True
            _terminar_proceso(proceso)
            break
        try:
            proceso.wait(timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            if timeout is not None and time.monotonic() - inicio >= timeout:
                _terminar_proceso(proceso)
                for hilo in hilos:
                    hilo.join(timeout=1)
                _cerrar_tuberias(proceso)
                raise subprocess.TimeoutExpired(comando, timeout)
    for hilo in hilos:
        hilo.join(timeout=2)
    _cerrar_tuberias(proceso)
    if cancelada:
        _borrar_salida_incompleta(cmd)
        raise DescargaCancelada("Descarga cancelada por el usuario.")
    return "".join(salida_lineas), "".join(error_lineas), proceso.returncode


def _crear_popen_instrumentado(popen_original, seguimiento: _SeguimientoFFmpeg):
    """Devuelve un sustituto de ``Popen`` que instrumenta solo a FFmpeg."""

    class PopenInstrumentado:
        @classmethod
        def run(cls, cmd, *args, timeout=None, input=None, **kwargs):
            if (
                input is not None
                or not isinstance(cmd, (list, tuple))
                or not _es_orden_ffmpeg(cmd)
            ):
                return popen_original.run(
                    cmd, *args, timeout=timeout, input=input, **kwargs
                )
            return _ejecutar_ffmpeg_con_progreso(
                popen_original, list(cmd), seguimiento, timeout=timeout, **kwargs
            )

    return PopenInstrumentado


@contextmanager
def _instrumentar_ffmpeg(seguimiento: _SeguimientoFFmpeg):
    """Sustituye temporalmente el ``Popen`` de los posprocesadores de yt-dlp.

    Si yt-dlp cambia su estructura interna, se continúa sin instrumentación
    (la descarga funciona igual, solo sin progreso del posprocesado).
    """
    try:
        from yt_dlp.postprocessor import ffmpeg as modulo_ffmpeg
    except Exception:
        yield
        return
    original = getattr(modulo_ffmpeg, "Popen", None)
    if original is None or not hasattr(original, "run"):
        yield
        return
    with _CANDADO_FFMPEG:
        modulo_ffmpeg.Popen = _crear_popen_instrumentado(original, seguimiento)
        try:
            yield
        finally:
            modulo_ffmpeg.Popen = original


class _VigilanteEspacio:
    """Aborta la descarga si el disco se queda sin espacio durante la transferencia."""

    def __init__(self, intervalo: float = _INTERVALO_ESPACIO) -> None:
        self.intervalo = intervalo
        self._ultimo = 0.0

    def __call__(self, estado: dict) -> None:
        if estado.get("status") != "downloading":
            return
        ahora = time.monotonic()
        if self._ultimo and ahora - self._ultimo < self.intervalo:
            return
        self._ultimo = ahora
        total = estado.get("total_bytes") or estado.get("total_bytes_estimate")
        hecho = estado.get("downloaded_bytes") or 0
        if not total:
            return
        restante = max(0.0, float(total) - float(hecho))
        ruta = estado.get("tmpfilename") or estado.get("filename")
        if not ruta:
            return
        carpeta = Path(ruta).parent
        try:
            libre = shutil.disk_usage(carpeta).free
        except OSError:
            return
        if libre < restante + MARGEN_ESPACIO:
            raise EspacioInsuficiente(
                "No hay espacio suficiente en disco para completar la descarga: "
                f"faltan ~{_formatear_tamano(restante)} y quedan "
                f"{_formatear_tamano(libre)} libres en {carpeta}."
            )


# --------------------------------------------------------------------------
# Estimación del tamaño de descarga (a partir de los formatos de yt-dlp)
# --------------------------------------------------------------------------
def _tamano_formato(formato: dict, duracion: float | None) -> float | None:
    tamano = formato.get("filesize") or formato.get("filesize_approx")
    if tamano:
        return float(tamano)
    if duracion:
        tasa = formato.get("tbr") or formato.get("abr")
        if tasa:
            return float(tasa) * 1000.0 / 8.0 * float(duracion)
    return None


def _estimar_video(
    formatos: list[dict], altura: int | None, duracion: float | None
) -> float | None:
    """Bytes aproximados de la mejor combinación de video + audio a ``altura``."""
    video_solo: list[dict] = []
    progresivos: list[dict] = []
    for formato in formatos:
        vcodec = formato.get("vcodec")
        acodec = formato.get("acodec")
        if vcodec in (None, "none"):
            continue
        alto = formato.get("height")
        if altura is not None and (
            not isinstance(alto, (int, float)) or alto > altura
        ):
            continue
        if acodec in (None, "none"):
            video_solo.append(formato)
        else:
            progresivos.append(formato)

    if video_solo:
        avc = [f for f in video_solo if str(f.get("vcodec") or "").startswith("avc1")]
        grupo = avc or video_solo
        video = max(
            grupo, key=lambda f: (f.get("height") or 0, f.get("tbr") or 0)
        )
        tamano_video = _tamano_formato(video, duracion)
        if tamano_video is None:
            return None
        audios = [
            f
            for f in formatos
            if f.get("acodec") not in (None, "none")
            and f.get("vcodec") in (None, "none")
        ]
        tamano_audio = 0.0
        if audios:
            mp4a = [f for f in audios if str(f.get("acodec") or "").startswith("mp4a")]
            audio = max(
                mp4a or audios,
                key=lambda f: (f.get("tbr") or f.get("abr") or 0),
            )
            tamano_audio = _tamano_formato(audio, duracion)
            if tamano_audio is None and duracion:
                tamano_audio = float(duracion) * 16_000.0  # ~128 kbps
        return tamano_video + tamano_audio

    if progresivos:
        video = max(
            progresivos,
            key=lambda f: (
                str(f.get("vcodec") or "").startswith("avc1"),
                str(f.get("acodec") or "").startswith("mp4a"),
                f.get("height") or 0,
                f.get("tbr") or 0,
            ),
        )
        return _tamano_formato(video, duracion)
    return None


def _estimar_audio(formatos: list[dict], duracion: float | None) -> float | None:
    """Bytes aproximados del mejor audio solo (o del progresivo más liviano)."""
    audios = [
        f
        for f in formatos
        if f.get("acodec") not in (None, "none")
        and f.get("vcodec") in (None, "none")
    ]
    if audios:
        mp4a = [f for f in audios if str(f.get("acodec") or "").startswith("mp4a")]
        audio = max(
            mp4a or audios, key=lambda f: (f.get("tbr") or f.get("abr") or 0)
        )
        tamano = _tamano_formato(audio, duracion)
        if tamano is None and duracion:
            tamano = float(duracion) * 16_000.0  # ~128 kbps
        return tamano
    progresivos = [
        f
        for f in formatos
        if f.get("vcodec") not in (None, "none")
        and f.get("acodec") not in (None, "none")
    ]
    if progresivos:
        video = min(progresivos, key=lambda f: (f.get("tbr") or 0))
        return _tamano_formato(video, duracion)
    return None


def estimar_tamanos(info: dict) -> dict:
    """Estima bytes por calidad de video (``360``…``best``) y ``audio``.

    Usa ``filesize``/``filesize_approx`` y, si faltan, ``tbr`` × duración.
    Devuelve ``None`` en las claves que no se puedan estimar.
    """
    formatos = info.get("formats") or []
    if not isinstance(formatos, list):
        return {}
    duracion = info.get("duration")
    if not isinstance(duracion, (int, float)) or duracion <= 0:
        duracion = None
    resultado: dict = {}
    for calidad, altura in ALTURAS.items():
        resultado[calidad] = _estimar_video(formatos, altura, duracion)
    resultado["best"] = _estimar_video(formatos, None, duracion)
    resultado["audio"] = _estimar_audio(formatos, duracion)
    return {
        clave: int(valor) if valor is not None else None
        for clave, valor in resultado.items()
    }


def estimar_tamano_descarga(
    info: dict,
    formato: str = "video",
    calidad: str = "1080",
    formato_audio: str = "mp3",
    bitrate_audio: str = "192",
    recorte: tuple[str, str] | None = None,
) -> int | None:
    """Bytes aproximados del archivo final para la descarga configurada."""
    if formato == "subtitulos":
        return None
    duracion_original = info.get("duracion")
    if not isinstance(duracion_original, (int, float)) or duracion_original <= 0:
        duracion_original = None
    duracion = duracion_original
    factor = 1.0
    if recorte is not None:
        try:
            tramo = _segundos(recorte[1]) - _segundos(recorte[0])
        except ValueError:
            tramo = 0
        if tramo > 0:
            duracion = float(tramo)
            if duracion_original:
                factor = min(1.0, tramo / duracion_original)

    if formato == "audio":
        if not duracion:
            return None
        if formato_audio == "wav":
            return int(duracion * 44100 * 2 * 2)  # PCM 16 bits estéreo
        try:
            kbps = float(bitrate_audio)
        except (TypeError, ValueError):
            kbps = 192.0
        return int(duracion * kbps * 1000.0 / 8.0)

    tamanos = info.get("tamanos") or {}
    clave = calidad if calidad in tamanos else "best"
    base = tamanos.get(clave)
    if base is None:
        return None
    return int(base * factor)


_TIEMPO_SUBTITULO = re.compile(
    r"^\s*\d{1,2}:\d{2}(?::\d{2})?[\.,]\d{3}\s*-->\s*\d{1,2}:\d{2}"
)
_ETIQUETA_SUBTITULO = re.compile(r"<[^>]+>")


def _texto_desde_subtitulos(contenido: str) -> str:
    """Convierte el contenido de un VTT/SRT en texto plano legible.

    Quita cabeceras, tiempos, etiquetas de estilo y líneas repetidas
    (los subtítulos automáticos de YouTube suelen repetir la línea anterior).
    """
    lineas: list[str] = []
    for linea in contenido.splitlines():
        limpia = linea.strip()
        if not limpia:
            continue
        if limpia.upper().startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        if _TIEMPO_SUBTITULO.match(limpia) or limpia.isdigit():
            continue
        limpia = html.unescape(_ETIQUETA_SUBTITULO.sub("", limpia)).strip()
        if not limpia:
            continue
        if lineas and lineas[-1] == limpia:
            continue
        lineas.append(limpia)
    return "\n".join(lineas) + ("\n" if lineas else "")


def _rutas_subtitulos(carpeta: Path, info: dict, ruta_video: Path | None) -> list[Path]:
    """Devuelve los archivos de subtítulo asociados a la descarga."""
    encontrados: set[Path] = set()
    solicitados = info.get("requested_subtitles") or {}
    if isinstance(solicitados, dict):
        for datos in solicitados.values():
            if isinstance(datos, dict) and datos.get("filepath"):
                encontrados.add(Path(datos["filepath"]))
    if ruta_video is not None:
        base = ruta_video.with_suffix("").name
        for extension in ("vtt", "srt", "ass", "lrc"):
            patron = f"{glob.escape(base)}.*.{extension}"
            encontrados.update(carpeta.glob(patron))
    return sorted(
        ruta
        for ruta in encontrados
        if ruta.is_file() and ruta.suffix.lower() in (".vtt", ".srt", ".ass", ".lrc")
    )


def _convertir_subtitulos_a_txt(
    carpeta: Path, info: dict, ruta_video: Path | None
) -> list[Path]:
    """Convierte los subtítulos descargados a ``.txt`` y elimina el original."""
    convertidos: list[Path] = []
    for ruta in _rutas_subtitulos(carpeta, info, ruta_video):
        try:
            contenido = ruta.read_text(encoding="utf-8", errors="replace")
            destino = ruta.with_suffix(".txt")
            destino.write_text(_texto_desde_subtitulos(contenido), encoding="utf-8")
            ruta.unlink()
        except OSError:
            continue
        convertidos.append(destino)
    return convertidos


def crear_opciones(
    url: str,
    formato: str = "video",
    calidad: str = "1080",
    subtitulos: bool = False,
    subtitulos_formato: str = "srt",
    carpeta_salida: str | Path = DOWNLOAD_DIR,
    al_progreso: Callable[[dict], None] | None = None,
    noplaylist: bool = True,
    formato_audio: str = "mp3",
    bitrate_audio: str = "192",
    cancelacion: threading.Event | None = None,
    incrustar_subtitulos: bool = False,
    portada: bool = False,
    guardar_miniatura: bool = False,
    metadatos: bool = False,
    recorte: tuple[str, str] | None = None,
    cookies: str | None = None,
    subtitulos_automaticos: bool = True,
) -> dict:
    """Devuelve las opciones de ``yt_dlp.YoutubeDL`` para esta descarga.

    Parámetros
    ----------
    url: dirección del video.
    formato: ``"video"`` (MP4) o ``"audio"`` (MP3 192 kbps).
    calidad: ``"360"``, ``"720"``, ``"1080"``, ``"1440"``, ``"2160"`` o
        ``"best"`` para la máxima disponible.
    subtitulos: descarga subtítulos en español e inglés.
    carpeta_salida: destino de los archivos.
    al_progreso: callback que recibe el diccionario de estado de yt-dlp.
    """
    if formato not in FORMATOS:
        raise ValueError(f"Formato no soportado: {formato!r}")
    if calidad not in (*CALIDADES, "best"):
        raise ValueError(f"Calidad no soportada: {calidad!r}")
    if formato_audio not in AUDIO_FORMATOS:
        raise ValueError(f"Formato de audio no soportado: {formato_audio!r}")
    if bitrate_audio not in AUDIO_BITRATES:
        raise ValueError(f"Bitrate de audio no soportado: {bitrate_audio!r}")
    if subtitulos_formato not in SUBTITULOS_FORMATOS:
        raise ValueError(
            f"Formato de subtítulos no soportado: {subtitulos_formato!r}"
        )
    if cookies is not None and cookies != "ninguno" and cookies not in NAVEGADORES_COOKIES:
        raise ValueError(f"Navegador de cookies no soportado: {cookies!r}")
    if recorte is not None:
        _validar_recorte(recorte)
    if not url_valida(url):
        raise URLInvalida(f"URL inválida: {url!r}")

    carpeta = Path(carpeta_salida)
    opciones: dict = {
        "outtmpl": str(carpeta / "%(title)s [%(id)s].%(ext)s"),
        "noplaylist": noplaylist,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        # Evita que yt-dlp use un archivo de configuración ajeno al proyecto.
        "ignoreconfig": True,
        # Sin caché en el perfil del usuario: todo lo escribe en la salida.
        "cachedir": False,
    }
    if noplaylist:
        # En una URL de lista explícita (playlist?list=…) yt-dlp ignora
        # ``noplaylist`` y descarga todos los elementos. Limitar a 1 hace que
        # la casilla "lista completa" desactivada también surta efecto ahí.
        opciones["playlist_items"] = "1"

    if formato == "subtitulos":
        opciones["skip_download"] = True
        subtitulos = True  # el modo solo subtítulos implica descargarlos
    elif formato == "audio":
        opciones.update(
            {
                "format": "bestaudio/best",
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": formato_audio,
                        "preferredquality": bitrate_audio,
                    }
                ],
            }
        )
    else:
        opciones["format"] = _formato_video(ALTURAS.get(calidad))
        opciones["merge_output_format"] = "mp4"

    if subtitulos:
        opciones["writesubtitles"] = True
        if subtitulos_automaticos:
            opciones["writeautomaticsub"] = True
        opciones["subtitleslangs"] = list(SUBTITULOS_IDIOMAS)
        # Para TXT descargamos primero VTT/SRT y lo convertimos nosotros.
        formato_ytdlp = "vtt" if subtitulos_formato == "txt" else subtitulos_formato
        opciones["subtitlesformat"] = f"{formato_ytdlp}/best"
        if incrustar_subtitulos and formato != "subtitulos":
            # embedsubtitles añade FFmpegEmbedSubtitle; mantiene el texto aparte.
            opciones["embedsubtitles"] = True

    posprocesadores = opciones.setdefault("postprocessors", [])
    if subtitulos and subtitulos_formato == "srt":
        # yt-dlp suele recibir VTT; FFmpeg lo convierte a SRT y borra el VTT.
        posprocesadores.append({"key": "FFmpegSubtitlesConvertor", "format": "srt"})
    if formato == "video" and (portada or guardar_miniatura):
        opciones["writethumbnail"] = True
        if guardar_miniatura:
            # Algunos sitios (p. ej. TikTok) sirven la miniatura desde una URL
            # acabada en «.image» y yt-dlp la guarda con esa extensión aunque
            # su contenido sea JPEG/WebP. Se convierte a PNG antes de continuar.
            posprocesadores.append(
                {
                    "key": "FFmpegThumbnailsConvertor",
                    "format": "png",
                    "when": "before_dl",
                }
            )
        if portada:
            # already_have_thumbnail evita que yt-dlp borre la miniatura tras incrustarla.
            posprocesadores.append(
                {"key": "EmbedThumbnail", "already_have_thumbnail": guardar_miniatura}
            )
    if metadatos and formato != "subtitulos":
        posprocesadores.append({"key": "FFmpegMetadata"})
    if not posprocesadores:
        opciones.pop("postprocessors")

    if recorte is not None and formato != "subtitulos":
        opciones["download_ranges"] = _crear_rango(recorte)
        opciones["force_keyframes_at_cuts"] = True

    if cookies and cookies != "ninguno":
        opciones["cookiesfrombrowser"] = (cookies,)

    # El hook de cancelación va primero para abortar antes de seguir.
    hooks = []
    hook_cancelacion = _crear_hook_cancelacion(cancelacion)
    if hook_cancelacion is not None:
        hooks.append(hook_cancelacion)
    hook = _crear_hook_progreso(al_progreso)
    if hook is not None:
        hooks.append(hook)
    if hooks:
        opciones["progress_hooks"] = hooks

    return opciones


# --------------------------------------------------------------------------
# Descarga
# --------------------------------------------------------------------------
def _es_error_subtitulos(mensaje: str) -> bool:
    """True si el mensaje de yt-dlp corresponde a un fallo de subtítulos."""
    texto = mensaje.lower()
    return any(
        clave in texto
        for clave in (
            "unable to download video subtitles",
            "unable to download subtitles",
            "error converting subtitles",
            "subtitlesconvertor",
            "subtitles for '",
        )
    )


def _clasificar_error(mensaje: str) -> ErrorDescarga:
    """Traduce el mensaje de yt-dlp a una excepción propia."""
    texto = mensaje.lower()

    if "cancelada" in texto:
        return DescargaCancelada("Descarga cancelada por el usuario.")
    if "no hay espacio suficiente" in texto:
        return EspacioInsuficiente(mensaje)
    if any(
        clave in texto
        for clave in (
            "ffmpeg not found",
            "ffprobe not found",
            "ffprobe and ffmpeg not found",
            "ffmpeg and ffprobe not found",
            "ffmpeg is not installed",
            "ffprobe is not installed",
            "ffmpeg not installed",
            "ffprobe not installed",
        )
    ):
        return FFmpegAusente(
            "FFmpeg no está disponible o es demasiado antiguo. "
            "Instálalo y añádelo al PATH."
        )
    if "ffmpeg exited with code" in texto:
        # FFmpeg está presente pero falló al procesar (por ejemplo, un recorte
        # que empieza después del final del video): no es un problema de instalación.
        return ErrorDescarga(f"FFmpeg no pudo procesar el archivo: {mensaje}")
    if any(
        clave in texto
        for clave in (
            "private video",
            "sign in to confirm your age",
            "age-restricted",
            "members-only",
            "join this channel",
            "video unavailable",
            "this video is unavailable",
            "not available in your country",
            "available in your country",
            "has been removed",
            "requested format is not available",
            "unsupported url",
        )
    ):
        return VideoRestringido(f"No se puede descargar este video: {mensaje}")
    if any(
        clave in texto
        for clave in (
            "urlopen error",
            "timed out",
            "connection",
            "getaddrinfo",
            "name resolution",
            "temporary failure",
            "http error 5",
            "network is unreachable",
        )
    ):
        return ErrorDeRed(f"Problema de conexión: {mensaje}")

    return ErrorDescarga(f"Fallo la descarga: {mensaje}")


def _transcribir_a_archivo(
    media: str | Path,
    base_sin_extension: str | Path,
    formato_salida: str,
    modelo: str,
    al_progreso: Callable[[dict], None] | None,
    cancelacion: threading.Event | None,
    duracion: float | None = None,
    ffmpeg_local: Path | None = None,
) -> Path:
    """Transcribe ``media`` y escribe el resultado junto al archivo base."""

    def progreso(fraccion: float) -> None:
        if al_progreso is not None:
            al_progreso({"status": "transcribiendo", "porcentaje": fraccion * 100})

    if al_progreso is not None:
        al_progreso({"status": "transcribiendo", "porcentaje": 0})
    try:
        segmentos = transcripcion.transcribir(
            media,
            modelo=modelo,
            al_progreso=progreso,
            cancelacion=cancelacion,
            duracion=duracion,
        )
    except transcripcion.TranscripcionCancelada as exc:
        raise DescargaCancelada(str(exc)) from exc
    except transcripcion.ErrorTranscripcion as exc:
        raise TranscripcionFallida(str(exc)) from exc
    if not segmentos:
        raise TranscripcionFallida("Whisper no detectó voz en el audio.")
    ruta_salida = Path(f"{base_sin_extension}.{formato_salida}")
    try:
        return transcripcion.escribir_transcripcion(
            segmentos, ruta_salida, formato_salida
        )
    except (OSError, transcripcion.ErrorTranscripcion) as exc:
        raise TranscripcionFallida(
            f"No se pudo guardar la transcripción: {exc}"
        ) from exc


def _incrustar_subtitulo(ruta_video: Path, ruta_subtitulo: Path) -> None:
    """Incrusta (softsub) un SRT/VTT en un MP4; si falla, deja el archivo aparte."""
    ruta_video = Path(ruta_video)
    if ruta_video.suffix.lower() != ".mp4":
        return
    local = ruta_ffmpeg_local()
    ejecutable = str(local) if local is not None else (shutil.which("ffmpeg") or "ffmpeg")
    salida = ruta_video.with_name(ruta_video.stem + ".subs.mp4")
    comando = [
        ejecutable,
        "-y",
        "-i",
        str(ruta_video),
        "-i",
        str(ruta_subtitulo),
        "-map",
        "0",
        "-map",
        "1:0",
        "-c",
        "copy",
        "-c:s",
        "mov_text",
        "-metadata:s:s:0",
        "language=spa",
        str(salida),
    ]
    try:
        resultado = subprocess.run(
            comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
        )
    except OSError:
        return
    if resultado.returncode == 0 and salida.exists():
        salida.replace(ruta_video)
    else:
        salida.unlink(missing_ok=True)


def _transcribir_solo_audio(
    url: str,
    base_sin_extension: str | Path,
    formato_salida: str,
    modelo: str,
    carpeta: Path,
    al_progreso: Callable[[dict], None] | None,
    cancelacion: threading.Event | None,
    noplaylist: bool,
    cookies: str | None,
    ffmpeg_local: Path | None,
) -> Path:
    """Descarga solo el audio en una carpeta temporal y lo transcribe."""
    with tempfile.TemporaryDirectory(prefix="descargadorvideo_") as temporal:
        temporal_path = Path(temporal)
        opciones = {
            "outtmpl": str(temporal_path / "audio.%(ext)s"),
            "format": "bestaudio/best",
            "noplaylist": noplaylist,
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
            "ignoreconfig": True,
            "cachedir": False,
        }
        if noplaylist:
            opciones["playlist_items"] = "1"
        if cookies and cookies != "ninguno":
            opciones["cookiesfrombrowser"] = (cookies,)
        if ffmpeg_local is not None:
            opciones["ffmpeg_location"] = str(ffmpeg_local)
        hooks = []
        hook_cancelacion = _crear_hook_cancelacion(cancelacion)
        if hook_cancelacion is not None:
            hooks.append(hook_cancelacion)
        hook_progreso = _crear_hook_progreso(al_progreso)
        if hook_progreso is not None:
            hooks.append(hook_progreso)
        if hooks:
            opciones["progress_hooks"] = hooks
        try:
            with yt_dlp.YoutubeDL(opciones) as ydl:
                info = ydl.extract_info(url, download=True)
                if info is None:
                    raise ErrorDescarga("yt-dlp no devolvió información del video.")
                if "entries" in info:
                    info = next(iter(info["entries"]))
                if cancelacion is not None and cancelacion.is_set():
                    raise DescargaCancelada("Descarga cancelada por el usuario.")
                descargas = info.get("requested_downloads") or []
                ruta_audio = None
                if descargas and descargas[0].get("filepath"):
                    ruta_audio = Path(descargas[0]["filepath"])
                elif info.get("filepath"):
                    ruta_audio = Path(info["filepath"])
                if ruta_audio is None or not ruta_audio.exists():
                    candidatos = [p for p in temporal_path.iterdir() if p.is_file()]
                    ruta_audio = candidatos[0] if candidatos else None
                if ruta_audio is None:
                    raise ErrorDescarga("No se pudo descargar el audio para transcribir.")
                duracion = info.get("duration")
                return _transcribir_a_archivo(
                    ruta_audio,
                    base_sin_extension,
                    formato_salida,
                    modelo,
                    al_progreso,
                    cancelacion,
                    duracion=duracion,
                    ffmpeg_local=ffmpeg_local,
                )
        except DownloadError as exc:
            raise _clasificar_error(str(exc)) from exc


def descargar(
    url: str,
    formato: str = "video",
    calidad: str = "1080",
    subtitulos: bool = False,
    subtitulos_formato: str = "srt",
    carpeta_salida: str | Path = DOWNLOAD_DIR,
    al_progreso: Callable[[dict], None] | None = None,
    formato_audio: str = "mp3",
    bitrate_audio: str = "192",
    cancelacion: threading.Event | None = None,
    noplaylist: bool = True,
    incrustar_subtitulos: bool = False,
    portada: bool = False,
    guardar_miniatura: bool = False,
    metadatos: bool = False,
    recorte: tuple[str, str] | None = None,
    cookies: str | None = None,
    transcribir_sin_subtitulos: bool = False,
    modelo_transcripcion: str = transcripcion.MODELO_POR_DEFECTO,
) -> Path:
    """Descarga ``url`` y devuelve la ruta del archivo final.

    Si ``subtitulos`` está activo y la plataforma no entrega subtítulos,
    ``transcribir_sin_subtitulos`` genera la transcripción con Whisper a partir
    del audio descargado. Lanza ``ErrorDescarga`` (o una subclase) ante
    cualquier problema conocido. Si ``cancelacion`` se activa, aborta con
    ``DescargaCancelada``.
    """
    if transcribir_sin_subtitulos and modelo_transcripcion not in (
        transcripcion.MODELOS_TRANSCRIPCION
    ):
        raise ValueError(f"Modelo de transcripción no soportado: {modelo_transcripcion!r}")

    opciones = crear_opciones(
        url,
        formato=formato,
        calidad=calidad,
        subtitulos=subtitulos,
        subtitulos_formato=subtitulos_formato,
        carpeta_salida=carpeta_salida,
        al_progreso=al_progreso,
        noplaylist=noplaylist,
        formato_audio=formato_audio,
        bitrate_audio=bitrate_audio,
        cancelacion=cancelacion,
        incrustar_subtitulos=incrustar_subtitulos,
        portada=portada,
        guardar_miniatura=guardar_miniatura,
        metadatos=metadatos,
        recorte=recorte,
        cookies=cookies,
    )
    if cancelacion is not None and cancelacion.is_set():
        raise DescargaCancelada("Descarga cancelada por el usuario.")

    if not ffmpeg_disponible():
        raise FFmpegAusente(
            "FFmpeg no está en el PATH; es necesario para el MP3 y para unir "
            "video y audio."
        )

    carpeta = Path(carpeta_salida)
    carpeta.mkdir(parents=True, exist_ok=True)

    # Si FFmpeg viaja junto al ejecutable, se le indica a yt-dlp dónde está.
    ffmpeg_local = ruta_ffmpeg_local()
    if ffmpeg_local is not None:
        opciones["ffmpeg_location"] = str(ffmpeg_local)

    duracion_recorte = None
    if recorte is not None:
        try:
            duracion_recorte = float(
                max(0, _segundos(recorte[1]) - _segundos(recorte[0]))
            )
        except ValueError:
            duracion_recorte = None
    seguimiento = _SeguimientoFFmpeg(
        al_progreso=_crear_hook_progreso(al_progreso),
        cancelacion=cancelacion,
        duracion_recorte=duracion_recorte,
    )

    def preparar(opts: dict) -> dict:
        if al_progreso is not None or cancelacion is not None:
            opts["postprocessor_hooks"] = [seguimiento.al_postprocesar]
        # Se añade al final para que el estado de progreso normal ya se haya enviado.
        opts.setdefault("progress_hooks", []).append(_VigilanteEspacio())
        return opts

    preparar(opciones)

    def extraer(opts: dict) -> tuple[dict, Path | None, Path]:
        with _instrumentar_ffmpeg(seguimiento):
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                if info is None:
                    raise ErrorDescarga("yt-dlp no devolvió información del video.")
                if "entries" in info:  # lista: tomamos el primer elemento
                    info = next(iter(info["entries"]))
                ruta = _ruta_final(ydl, info)
                base = Path(ydl.prepare_filename(info)).with_suffix("")
        return info, ruta, base

    try:
        try:
            info, ruta, base = extraer(opciones)
        except DownloadError as exc:
            mensaje = str(exc)
            if not (
                subtitulos
                and formato != "subtitulos"
                and _es_error_subtitulos(mensaje)
            ):
                raise _clasificar_error(mensaje) from exc
            if not transcribir_sin_subtitulos:
                raise SubtitulosNoDisponibles(mensaje) from exc
            # Reintenta sin subtítulos y luego transcribe el audio.
            opciones_sin_subs = crear_opciones(
                url,
                formato=formato,
                calidad=calidad,
                subtitulos=False,
                subtitulos_formato=subtitulos_formato,
                carpeta_salida=carpeta_salida,
                al_progreso=al_progreso,
                noplaylist=noplaylist,
                formato_audio=formato_audio,
                bitrate_audio=bitrate_audio,
                cancelacion=cancelacion,
                incrustar_subtitulos=False,
                portada=portada,
                guardar_miniatura=guardar_miniatura,
                metadatos=metadatos,
                recorte=recorte,
                cookies=cookies,
            )
            if ffmpeg_local is not None:
                opciones_sin_subs["ffmpeg_location"] = str(ffmpeg_local)
            preparar(opciones_sin_subs)
            try:
                info, ruta, base = extraer(opciones_sin_subs)
            except DownloadError as exc2:
                raise _clasificar_error(str(exc2)) from exc2
    except (DescargaCancelada, EspacioInsuficiente):
        raise

    ruta_subtitulos: Path | None = None
    if subtitulos and subtitulos_formato == "txt":
        convertidos = _convertir_subtitulos_a_txt(
            carpeta, info, ruta if formato != "subtitulos" else None
        )
        if convertidos:
            ruta_subtitulos = convertidos[0]
    elif subtitulos:
        encontrados = _rutas_subtitulos(
            carpeta, info, ruta if formato != "subtitulos" else None
        )
        if encontrados:
            ruta_subtitulos = encontrados[0]

    if subtitulos and ruta_subtitulos is None:
        if not transcribir_sin_subtitulos:
            if formato == "subtitulos":
                raise ErrorDescarga(
                    "Este video no tiene subtítulos disponibles en la plataforma."
                )
        elif formato == "subtitulos":
            transcripcion_path = _transcribir_solo_audio(
                url,
                base,
                subtitulos_formato,
                modelo_transcripcion,
                carpeta,
                al_progreso,
                cancelacion,
                noplaylist,
                cookies,
                ffmpeg_local,
            )
            return transcripcion_path
        else:
            if ruta is None or not Path(ruta).exists():
                raise ErrorDescarga(
                    "La descarga terminó pero no se encontró el archivo."
                )
            ruta_subtitulos = _transcribir_a_archivo(
                ruta,
                Path(ruta).with_suffix(""),
                subtitulos_formato,
                modelo_transcripcion,
                al_progreso,
                cancelacion,
                duracion=info.get("duration"),
                ffmpeg_local=ffmpeg_local,
            )
            if incrustar_subtitulos and subtitulos_formato in ("srt", "vtt"):
                _incrustar_subtitulo(Path(ruta), ruta_subtitulos)
    elif formato == "subtitulos":
        if ruta_subtitulos is not None:
            ruta = ruta_subtitulos

    if ruta is None or not Path(ruta).exists():
        raise ErrorDescarga("La descarga terminó pero no se encontró el archivo.")
    return Path(ruta)


def obtener_info(url: str) -> dict:
    """Consulta los metadatos del video sin descargarlo.

    Devuelve ``{"titulo", "canal", "duracion"}``; ``duracion`` puede ser None.
    """
    if not url_valida(url):
        raise URLInvalida(f"URL inválida: {url!r}")
    opciones = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "ignoreconfig": True,
        "cachedir": False,
        "skip_download": True,
    }
    try:
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as exc:
        raise _clasificar_error(str(exc)) from exc
    if not info:
        raise ErrorDescarga("yt-dlp no devolvió información del video.")
    if "entries" in info:
        info = next(iter(info["entries"]))
        if not info:
            raise ErrorDescarga("La lista de reproducción está vacía.")
    subtitulos = []
    automaticos = []
    if info.get("subtitles"):
        subtitulos = sorted(info["subtitles"].keys())
    if info.get("automatic_captions"):
        automaticos = sorted(info["automatic_captions"].keys())
    return {
        "titulo": info.get("title") or "",
        "canal": info.get("channel") or info.get("uploader") or "",
        "duracion": info.get("duration"),
        "subtitulos": subtitulos,
        "automaticos": automaticos,
        "tamanos": estimar_tamanos(info),
    }


def _ruta_final(ydl: yt_dlp.YoutubeDL, info: dict) -> Path | None:
    """Obtiene la ruta definitiva (ya posprocesada) del archivo descargado."""
    descargas = info.get("requested_downloads") or []
    if descargas and descargas[0].get("filepath"):
        return Path(descargas[0]["filepath"])
    if info.get("filepath"):
        return Path(info["filepath"])
    return Path(ydl.prepare_filename(info))


# --------------------------------------------------------------------------
# Prueba manual desde consola: python -m app.downloader <url> [opciones]
# --------------------------------------------------------------------------
def _main(argv: list[str]) -> int:
    import argparse

    analizador = argparse.ArgumentParser(description="Prueba del núcleo de descarga")
    analizador.add_argument("url")
    analizador.add_argument("--formato", choices=FORMATOS, default="video")
    analizador.add_argument(
        "--calidad", choices=[*CALIDADES, "best"], default="1080"
    )
    analizador.add_argument("--subtitulos", action="store_true")
    analizador.add_argument(
        "--subtitulos-formato", choices=config.SUBTITULOS_FORMATOS, default="srt"
    )
    analizador.add_argument("--formato-audio", choices=AUDIO_FORMATOS, default="mp3")
    analizador.add_argument("--bitrate", choices=AUDIO_BITRATES, default="192")
    analizador.add_argument("--incrustar-subtitulos", action="store_true")
    analizador.add_argument("--portada", action="store_true")
    analizador.add_argument("--guardar-miniatura", action="store_true")
    analizador.add_argument("--metadatos", action="store_true")
    analizador.add_argument("--recorte", nargs=2, metavar=("INICIO", "FIN"))
    analizador.add_argument("--cookies", choices=NAVEGADORES_COOKIES)
    analizador.add_argument("--playlist", action="store_true")
    analizador.add_argument("--carpeta", default=str(DOWNLOAD_DIR))
    args = analizador.parse_args(argv)

    def mostrar(estado: dict) -> None:
        if estado.get("status") == "downloading":
            total = estado.get("total_bytes") or estado.get("total_bytes_estimate")
            descargado = estado.get("downloaded_bytes", 0)
            if total:
                pct = descargado / total * 100
                print(f"\r{pct:5.1f}%  {descargado}/{total} bytes", end="", flush=True)
        elif estado.get("status") == "finished":
            print("\nPosprocesando…")

    try:
        ruta = descargar(
            args.url,
            formato=args.formato,
            calidad=args.calidad,
            subtitulos=args.subtitulos,
            subtitulos_formato=args.subtitulos_formato,
            carpeta_salida=args.carpeta,
            al_progreso=mostrar,
            formato_audio=args.formato_audio,
            bitrate_audio=args.bitrate,
            noplaylist=not args.playlist,
            incrustar_subtitulos=args.incrustar_subtitulos,
            portada=args.portada,
            guardar_miniatura=args.guardar_miniatura,
            metadatos=args.metadatos,
            recorte=tuple(args.recorte) if args.recorte else None,
            cookies=args.cookies,
        )
    except ErrorDescarga as exc:
        print(f"\nERROR ({type(exc).__name__}): {exc}")
        return 1
    print(f"\nArchivo: {ruta}")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
