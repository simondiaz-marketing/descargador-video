"""Comprobaciones estáticas: la app no abre puertos ni escucha en red."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CODIGO = sorted((RAIZ / "app").glob("*.py")) + [RAIZ / "main.py"]

PROHIBIDOS = (
    "import socket",
    "from socket",
    "socket.",
    "socketserver",
    "http.server",
    "serve_forever",
    "wsgiref",
    "flask",
    "fastapi",
    "uvicorn",
)


def test_no_hay_servidores_ni_sockets_escuchando():
    for archivo in CODIGO:
        texto = archivo.read_text(encoding="utf-8")
        for token in PROHIBIDOS:
            assert token not in texto, f"{token!r} encontrado en {archivo.name}"
