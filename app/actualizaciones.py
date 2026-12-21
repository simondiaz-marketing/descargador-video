"""Comprobación de actualizaciones contra las Releases públicas de GitHub.

La aplicación solo hace peticiones HTTPS salientes a la API de GitHub. No abre
puertos ni servidores. Cualquier fallo (sin red, límite de peticiones, JSON
inválido) se devuelve como resultado de error para que la interfaz no se rompa.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from app import config

REPO = "simondiaz-marketing/descargador-video"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases"
ASSET_INSTALADOR = "DescargadorVideo-Setup.exe"

ESTADO_FILE = config.USER_DATA_DIR / "actualizaciones.json"
INTERVALO_AUTOMATICO = 24 * 60 * 60  # segundos entre comprobaciones al iniciar
TIMEOUT = 6.0
MAX_RESPUESTA = 512 * 1024
MAX_NOTAS = 600

_PATRON_VERSION = re.compile(r"^[vV]?(\d+(?:\.\d+)*)(?:[-+].*)?$")


@dataclass(frozen=True)
class Actualizacion:
    """Datos de una Release más nueva que la versión instalada."""

    version: str
    etiqueta: str
    url_release: str
    url_descarga: str | None
    notas: str
    publicada: str | None = None


@dataclass(frozen=True)
class Resultado:
    """Resultado de una comprobación: ``disponible``, ``actualizada`` o ``error``."""

    estado: str
    version_actual: str
    actualizacion: Actualizacion | None = None
    detalle: str = ""


def partes_version(texto: object) -> tuple[int, ...] | None:
    """Convierte ``v0.3.0``, ``0.3`` o ``0.3.0-beta`` en una tupla numérica."""
    if not isinstance(texto, str):
        return None
    coincidencia = _PATRON_VERSION.match(texto.strip())
    if coincidencia is None:
        return None
    return tuple(int(parte) for parte in coincidencia.group(1).split("."))


def es_version_mas_nueva(disponible: object, actual: object) -> bool:
    """True solo si ambas versiones son válidas y ``disponible > actual``."""
    nueva = partes_version(disponible)
    instalada = partes_version(actual)
    if nueva is None or instalada is None:
        return False
    largo = max(len(nueva), len(instalada))
    return nueva + (0,) * (largo - len(nueva)) > instalada + (0,) * (
        largo - len(instalada)
    )


def recortar_notas(texto: object, limite: int = MAX_NOTAS) -> str:
    if not isinstance(texto, str):
        return ""
    limpio = texto.strip()
    if len(limpio) <= limite:
        return limpio
    return limpio[:limite].rstrip() + "…"


def _url_https(valor: object) -> bool:
    return isinstance(valor, str) and valor.startswith("https://")


def interpretar_release(
    datos: object, version_actual: str
) -> Actualizacion | None:
    """Extrae la actualización de la respuesta de GitHub, o None si no aplica."""
    if not isinstance(datos, dict):
        return None
    etiqueta = datos.get("tag_name")
    if not isinstance(etiqueta, str) or not es_version_mas_nueva(
        etiqueta, version_actual
    ):
        return None
    etiqueta = etiqueta.strip()
    version = etiqueta.lstrip("vV")

    url_release = datos.get("html_url")
    if not _url_https(url_release):
        url_release = RELEASES_URL

    url_descarga: str | None = None
    assets = datos.get("assets")
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict):
                continue
            nombre = asset.get("name")
            if not isinstance(nombre, str):
                continue
            if nombre.lower() != ASSET_INSTALADOR.lower():
                continue
            candidata = asset.get("browser_download_url")
            if _url_https(candidata):
                url_descarga = candidata
            break

    publicada = datos.get("published_at")
    return Actualizacion(
        version=version,
        etiqueta=etiqueta,
        url_release=url_release,
        url_descarga=url_descarga,
        notas=recortar_notas(datos.get("body")),
        publicada=publicada if isinstance(publicada, str) else None,
    )


def comprobar(
    version_actual: str | None = None,
    *,
    url: str = API_URL,
    timeout: float = TIMEOUT,
    abrir=None,
) -> Resultado:
    """Consulta la última Release y la compara con ``version_actual``.

    ``abrir`` permite inyectar un sustituto de ``urllib.request.urlopen`` en
    las pruebas; en producción se usa la conexión HTTPS estándar.
    """
    version_actual = version_actual or config.APP_VERSION
    abrir = abrir or urllib.request.urlopen
    peticion = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"DescargadorVideo/{version_actual}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="GET",
    )
    try:
        with abrir(peticion, timeout=timeout) as respuesta:
            crudo = respuesta.read(MAX_RESPUESTA + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            detalle = "Todavía no hay ninguna Release publicada en GitHub."
        elif exc.code in (403, 429):
            detalle = (
                "GitHub limitó temporalmente las comprobaciones. "
                "Inténtalo de nuevo más tarde."
            )
        else:
            detalle = f"GitHub respondió con el error HTTP {exc.code}."
        return Resultado("error", version_actual, detalle=detalle)
    except (urllib.error.URLError, TimeoutError, OSError):
        return Resultado(
            "error",
            version_actual,
            detalle=(
                "No se pudo conectar con GitHub. Comprueba tu conexión a "
                "Internet e inténtalo de nuevo."
            ),
        )
    except ValueError:
        return Resultado(
            "error", version_actual, detalle="No se pudo preparar la consulta."
        )

    if len(crudo) > MAX_RESPUESTA:
        return Resultado(
            "error",
            version_actual,
            detalle="La respuesta de GitHub es demasiado grande.",
        )
    try:
        datos = json.loads(crudo.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return Resultado(
            "error",
            version_actual,
            detalle="La respuesta de GitHub no tiene un formato válido.",
        )

    actualizacion = interpretar_release(datos, version_actual)
    if actualizacion is None:
        return Resultado("actualizada", version_actual)
    return Resultado("disponible", version_actual, actualizacion=actualizacion)


def _leer_estado(ruta: Path) -> dict:
    try:
        with ruta.open(encoding="utf-8") as archivo:
            datos = json.load(archivo)
    except (OSError, ValueError):
        return {}
    if not isinstance(datos, dict):
        return {}
    ultima = datos.get("ultima_comprobacion")
    if isinstance(ultima, bool) or not isinstance(ultima, (int, float)):
        return {}
    return {"ultima_comprobacion": float(ultima)}


def debe_comprobar_automaticamente(
    ahora: float | None = None,
    *,
    ruta: Path | None = None,
    intervalo: float = INTERVALO_AUTOMATICO,
) -> bool:
    """True si no hay una comprobación reciente registrada."""
    ahora = time.time() if ahora is None else ahora
    estado = _leer_estado(ruta or ESTADO_FILE)
    ultima = estado.get("ultima_comprobacion")
    if ultima is None:
        return True
    return ahora - ultima >= intervalo


def registrar_comprobacion(
    ahora: float | None = None, *, ruta: Path | None = None
) -> bool:
    """Guarda la marca de tiempo de la última comprobación (atómica)."""
    ahora = time.time() if ahora is None else ahora
    ruta = ruta or ESTADO_FILE
    temporal = ruta.with_name(ruta.name + ".tmp")
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with temporal.open("w", encoding="utf-8") as archivo:
            json.dump({"ultima_comprobacion": float(ahora)}, archivo)
        temporal.replace(ruta)
    except (OSError, TypeError, ValueError):
        try:
            temporal.unlink(missing_ok=True)
        except OSError:
            pass
        return False
    return True


def mensaje_actualizacion(resultado: Resultado) -> str:
    """Texto del diálogo que ofrece abrir la página de la nueva Release."""
    actualizacion = resultado.actualizacion
    if actualizacion is None:
        return ""
    lineas = [
        f"Hay una versión nueva disponible: {actualizacion.version}",
        f"Tienes instalada la versión {resultado.version_actual}.",
        "",
    ]
    if actualizacion.notas:
        lineas.extend(["Novedades:", actualizacion.notas, ""])
    lineas.append(
        "¿Quieres abrir la página de la Release para descargar el instalador? "
        "Al ejecutarlo encima de la instalación actual se conservan tus ajustes, "
        "tu historial y tus descargas."
    )
    return "\n".join(lineas)
