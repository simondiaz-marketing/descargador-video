"""Pruebas de la comprobación de actualizaciones, sin red real."""

import json
import urllib.error

import app.actualizaciones as actualizaciones
import app.ui as ui
from app import config


class _RespuestaFalsa:
    def __init__(self, cuerpo: bytes):
        self.cuerpo = cuerpo

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limite: int = -1) -> bytes:
        return self.cuerpo if limite < 0 else self.cuerpo[:limite]


def _release(version="v0.3.0", **extra):
    datos = {
        "tag_name": version,
        "html_url": f"https://github.com/simondiaz-marketing/descargador-video/releases/tag/{version}",
        "body": "Novedades de la versión.",
        "assets": [
            {
                "name": "DescargadorVideo-Setup.exe",
                "browser_download_url": f"https://github.com/simondiaz-marketing/descargador-video/releases/download/{version}/DescargadorVideo-Setup.exe",
            }
        ],
    }
    datos.update(extra)
    return datos


def test_partes_version_y_comparacion():
    assert actualizaciones.partes_version("v0.3.0") == (0, 3, 0)
    assert actualizaciones.partes_version("0.3.0-beta") == (0, 3, 0)
    assert actualizaciones.partes_version("texto") is None
    assert actualizaciones.es_version_mas_nueva("0.3.0", "0.2.1") is True
    assert actualizaciones.es_version_mas_nueva("v0.2.1", "0.2.1") is False
    assert actualizaciones.es_version_mas_nueva("0.2", "0.2.0") is False
    assert actualizaciones.es_version_mas_nueva("0.10", "0.9") is True
    assert actualizaciones.es_version_mas_nueva("no-es-version", "0.2.1") is False


def test_interpretar_release_extrae_instalador_y_notas():
    actualizacion = actualizaciones.interpretar_release(_release(), "0.2.1")
    assert actualizacion is not None
    assert actualizacion.version == "0.3.0"
    assert actualizacion.url_release.endswith("/v0.3.0")
    assert actualizacion.url_descarga.endswith("/DescargadorVideo-Setup.exe")
    assert "Novedades" in actualizacion.notas


def test_interpretar_release_ignora_versiones_iguales_o_antiguas():
    assert actualizaciones.interpretar_release(_release("v0.2.1"), "0.2.1") is None
    assert actualizaciones.interpretar_release(_release("v0.2.0"), "0.2.1") is None
    assert actualizaciones.interpretar_release("no-es-objeto", "0.2.1") is None


def test_interpretar_release_usa_pagina_generica_si_falta_url():
    datos = _release(html_url="javascript:alert(1)", assets="no-es-lista")
    actualizacion = actualizaciones.interpretar_release(datos, "0.2.1")
    assert actualizacion is not None
    assert actualizacion.url_release == actualizaciones.RELEASES_URL
    assert actualizacion.url_descarga is None


def test_comprobar_devuelve_actualizacion_disponible():
    peticiones = []

    def abrir(peticion, timeout=None):
        peticiones.append((peticion, timeout))
        return _RespuestaFalsa(json.dumps(_release()).encode("utf-8"))

    resultado = actualizaciones.comprobar("0.2.1", abrir=abrir)
    assert resultado.estado == "disponible"
    assert resultado.actualizacion.version == "0.3.0"
    peticion, timeout = peticiones[0]
    assert peticion.full_url == actualizaciones.API_URL
    assert peticion.get_method() == "GET"
    assert "DescargadorVideo/0.2.1" in peticion.get_header("User-agent")
    assert timeout == actualizaciones.TIMEOUT


def test_comprobar_al_dia():
    def abrir(_peticion, timeout=None):
        return _RespuestaFalsa(json.dumps(_release("v0.2.1")).encode("utf-8"))

    resultado = actualizaciones.comprobar("0.2.1", abrir=abrir)
    assert resultado.estado == "actualizada"
    assert resultado.actualizacion is None


def test_comprobar_sin_red_o_error_http_no_lanza():
    def sin_red(_peticion, timeout=None):
        raise urllib.error.URLError("sin conexion")

    resultado = actualizaciones.comprobar("0.2.1", abrir=sin_red)
    assert resultado.estado == "error"
    assert "conectar" in resultado.detalle

    def limite(_peticion, timeout=None):
        raise urllib.error.HTTPError(
            actualizaciones.API_URL, 403, "Forbidden", {}, None
        )

    resultado = actualizaciones.comprobar("0.2.1", abrir=limite)
    assert resultado.estado == "error"
    assert "limit" in resultado.detalle.lower()


def test_comprobar_respuesta_invalida_o_demasiado_grande():
    def json_roto(_peticion, timeout=None):
        return _RespuestaFalsa(b"{roto")

    assert actualizaciones.comprobar("0.2.1", abrir=json_roto).estado == "error"

    def enorme(_peticion, timeout=None):
        return _RespuestaFalsa(b"x" * (actualizaciones.MAX_RESPUESTA + 1))

    assert actualizaciones.comprobar("0.2.1", abrir=enorme).estado == "error"


def test_estado_limita_comprobacion_automatica_a_intervalo(tmp_path):
    ruta = tmp_path / "actualizaciones.json"
    assert actualizaciones.debe_comprobar_automaticamente(1000, ruta=ruta) is True
    assert actualizaciones.registrar_comprobacion(1000, ruta=ruta) is True
    intervalo = actualizaciones.INTERVALO_AUTOMATICO
    assert (
        actualizaciones.debe_comprobar_automaticamente(
            1000 + intervalo - 1, ruta=ruta
        )
        is False
    )
    assert (
        actualizaciones.debe_comprobar_automaticamente(1000 + intervalo, ruta=ruta)
        is True
    )


def test_estado_danado_se_ignora(tmp_path):
    ruta = tmp_path / "actualizaciones.json"
    ruta.write_text("{roto", encoding="utf-8")
    assert actualizaciones.debe_comprobar_automaticamente(1, ruta=ruta) is True


def test_registrar_comprobacion_no_lanza_si_no_puede_escribir(tmp_path):
    bloqueo = tmp_path / "archivo"
    bloqueo.write_text("x", encoding="utf-8")
    assert actualizaciones.registrar_comprobacion(1, ruta=bloqueo / "estado.json") is False


def test_mensaje_actualizacion_menciona_version_y_conserva_datos():
    resultado = actualizaciones.comprobar(
        "0.2.1",
        abrir=lambda _p, timeout=None: _RespuestaFalsa(
            json.dumps(_release()).encode("utf-8")
        ),
    )
    mensaje = actualizaciones.mensaje_actualizacion(resultado)
    assert "0.3.0" in mensaje
    assert "0.2.1" in mensaje
    assert "Novedades" in mensaje
    assert "conservan" in mensaje


def test_config_permite_desactivar_avisos(tmp_path):
    ruta = tmp_path / "config.json"
    assert config.DEFAULT_SETTINGS["buscar_actualizaciones"] is True
    ruta.write_text(
        json.dumps({"buscar_actualizaciones": False}), encoding="utf-8"
    )
    assert config.cargar_configuracion(ruta)["buscar_actualizaciones"] is False
    ruta.write_text(
        json.dumps({"buscar_actualizaciones": "no"}), encoding="utf-8"
    )
    assert config.cargar_configuracion(ruta)["buscar_actualizaciones"] is True


def test_interfaz_avisa_y_abre_release_solo_si_acepta(monkeypatch):
    class FalsaUI:
        raiz = None

        def __init__(self):
            self.estado = type("Var", (), {"get": lambda _self: "Listo."})()
            self._comprobando_actualizacion = True
            self.urls = []

        def _mostrar_estado(self, *_args):
            pass

        def _abrir_pagina_release(self, url):
            self.urls.append(url)

    resultado = actualizaciones.comprobar(
        "0.2.1",
        abrir=lambda _p, timeout=None: _RespuestaFalsa(
            json.dumps(_release()).encode("utf-8")
        ),
    )
    preguntas = []
    monkeypatch.setattr(
        ui.messagebox,
        "askyesno",
        lambda titulo, mensaje, **k: preguntas.append((titulo, mensaje)) or True,
    )
    falsa = FalsaUI()
    ui.Aplicacion._aplicar_resultado_actualizacion(falsa, False, resultado)
    assert falsa._comprobando_actualizacion is False
    assert len(preguntas) == 1
    assert falsa.urls == [resultado.actualizacion.url_release]

    avisos = []
    monkeypatch.setattr(
        ui.messagebox,
        "showwarning",
        lambda titulo, mensaje, **k: avisos.append((titulo, mensaje)),
    )
    ui.Aplicacion._aplicar_resultado_actualizacion(
        falsa, True, actualizaciones.Resultado("error", "0.2.1", detalle="sin red")
    )
    assert avisos and "sin red" in avisos[0][1]
