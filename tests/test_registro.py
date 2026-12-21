"""Pruebas del registro de errores (sin red ni disco fuera de tmp_path)."""

import app.registro as registro


def test_registra_texto_con_fecha_y_url(tmp_path):
    ruta = tmp_path / "errores.log"
    assert registro.registrar_error("https://ejemplo.com/v", "fallo X", ruta) is True
    contenido = ruta.read_text(encoding="utf-8")
    assert "https://ejemplo.com/v" in contenido
    assert "fallo X" in contenido


def test_registra_excepcion_con_traza(tmp_path):
    ruta = tmp_path / "errores.log"
    try:
        raise RuntimeError("boom")
    except RuntimeError as exc:
        assert registro.registrar_error("https://ejemplo.com/v", exc, ruta) is True
    contenido = ruta.read_text(encoding="utf-8")
    assert "RuntimeError: boom" in contenido
    assert "Traceback" in contenido


def test_no_lanza_si_no_puede_escribir(tmp_path):
    destino = tmp_path / "no_existe" / "errores.log"
    assert registro.registrar_error("u", "e", destino) is False


def test_rota_cuando_supera_el_limite(tmp_path, monkeypatch):
    monkeypatch.setattr(registro, "LIMITE_BYTES", 50)
    ruta = tmp_path / "errores.log"
    ruta.write_text("x" * 100, encoding="utf-8")
    assert registro.registrar_error("u", "nuevo", ruta) is True
    viejo = tmp_path / "errores.log.old"
    assert viejo.exists() and viejo.stat().st_size == 100
    contenido = ruta.read_text(encoding="utf-8")
    assert "nuevo" in contenido and "xxxx" not in contenido


def test_varia_llamadas_acumulan_lineas(tmp_path):
    ruta = tmp_path / "errores.log"
    registro.registrar_error("u1", "e1", ruta)
    registro.registrar_error("u2", "e2", ruta)
    contenido = ruta.read_text(encoding="utf-8")
    assert contenido.count("e1") == 1 and contenido.count("e2") == 1
