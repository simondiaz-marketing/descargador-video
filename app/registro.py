"""Registro local de errores de descarga (``errores.log``).

Nunca lanza: si el disco está lleno o no hay permisos, el fallo al registrar
no debe tumbar la descarga ni la interfaz.
"""

from __future__ import annotations

import traceback
from datetime import datetime
from pathlib import Path

from app import config

LIMITE_BYTES = 1024 * 1024  # 1 MiB; al superarlo se renombra a errores.log.old
MAX_ENTRADAS_OLD = 1


def registrar_error(
    url: str, error: BaseException | str, ruta: Path | None = None
) -> bool:
    """Añade una entrada con fecha, URL y traza. Devuelve False si no pudo."""
    ruta = ruta or config.ERROR_LOG
    try:
        _rotar_si_grande(ruta)
        ahora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lineas = [f"[{ahora}] URL: {url or '(vacía)'}"]
        if isinstance(error, BaseException):
            lineas.append(f"Error: {type(error).__name__}: {error}")
            traza = "".join(
                traceback.format_exception(type(error), error, error.__traceback__)
            )
            lineas.append(traza.rstrip())
        else:
            lineas.append(f"Error: {error}")
        lineas.append("-" * 60)
        with ruta.open("a", encoding="utf-8") as archivo:
            archivo.write("\n".join(lineas) + "\n")
    except OSError:
        return False
    return True


def _rotar_si_grande(ruta: Path) -> None:
    """Si el log supera el límite lo mueve a ``.old`` y empieza uno nuevo."""
    try:
        if ruta.exists() and ruta.stat().st_size > LIMITE_BYTES:
            viejo = ruta.with_name(ruta.name + ".old")
            viejo.unlink(missing_ok=True)
            ruta.replace(viejo)
    except OSError:
        pass  # si no se puede rotar, se seguirá añadiendo al archivo actual
