"""Pruebas del historial persistente (sin red)."""

from pathlib import Path

from app import config, historial


def test_historial_se_guarda_en_la_carpeta_de_datos():
    assert historial.HISTORIAL_FILE == config.USER_DATA_DIR / "historial.json"


def test_archivo_ausente_devuelve_lista_vacia(tmp_path):
    assert historial.cargar_historial(tmp_path / "no_existe.json") == []


def test_json_danado_o_no_lista_devuelve_vacio(tmp_path):
    ruta = tmp_path / "historial.json"
    ruta.write_text("{roto", encoding="utf-8")
    assert historial.cargar_historial(ruta) == []
    ruta.write_text('{"url": "x"}', encoding="utf-8")
    assert historial.cargar_historial(ruta) == []


def test_ida_y_vuelta_y_filtra_entradas_invalidas(tmp_path):
    ruta = tmp_path / "historial.json"
    entradas = [
        {"url": "https://a", "titulo": "A", "ruta": "a.mp4"},
        "basura",
        {"sin": "url"},
    ]
    assert historial.guardar_historial(entradas, ruta) is True
    assert historial.cargar_historial(ruta) == [
        {"url": "https://a", "titulo": "A", "ruta": "a.mp4"}
    ]


def test_agregar_pone_primero_y_respeta_limite(tmp_path, monkeypatch):
    monkeypatch.setattr(historial, "MAX_ENTRADAS", 3)
    ruta = tmp_path / "historial.json"
    for i in range(5):
        historial.agregar_entrada({"url": f"https://{i}"}, ruta)
    urls = [e["url"] for e in historial.cargar_historial(ruta)]
    assert urls == ["https://4", "https://3", "https://2"]


def test_quitar_entrada_por_indice(tmp_path):
    ruta = tmp_path / "historial.json"
    for i in range(3):
        historial.agregar_entrada({"url": f"https://{i}"}, ruta)
    restantes = historial.quitar_entrada(1, ruta)
    assert [e["url"] for e in restantes] == ["https://2", "https://0"]


def test_limpiar_historial_vacia_archivo(tmp_path):
    ruta = tmp_path / "historial.json"
    historial.agregar_entrada({"url": "https://a"}, ruta)
    historial.agregar_entrada({"url": "https://b"}, ruta)
    assert historial.limpiar_historial(ruta) == []
    assert historial.cargar_historial(ruta) == []


def test_guardar_en_ruta_imposible_no_lanza(tmp_path):
    bloqueo = tmp_path / "no_existe"
    bloqueo.write_text("archivo", encoding="utf-8")  # un archivo donde se espera carpeta
    ruta = bloqueo / "sub" / "h.json"
    assert historial.guardar_historial([{"url": "u"}], ruta) is False


def test_entrada_desde_descarga_tiene_campos(tmp_path):
    entrada = historial.entrada_desde_descarga(
        "https://v", "video", Path("carpeta/video.mp4"), "Título"
    )
    assert entrada["url"] == "https://v"
    assert entrada["ruta"].endswith("video.mp4")
    assert entrada["estado"] == "completado"
    assert entrada["formato"] == "video"
    assert "fecha" in entrada
