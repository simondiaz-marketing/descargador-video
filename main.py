"""Punto de entrada de la aplicación de escritorio."""

from app.config import ensure_dirs
from app.ui import ejecutar


def main() -> None:
    ensure_dirs()
    ejecutar()


if __name__ == "__main__":
    main()
