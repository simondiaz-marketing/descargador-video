"""Pruebas del posprocesado instrumentado, espacio en disco y estimaciones."""

import subprocess
import threading
from types import SimpleNamespace

import pytest

import app.ui as ui
from app import downloader
from app.downloader import (
    DescargaCancelada,
    EspacioInsuficiente,
    _SeguimientoFFmpeg,
    _VigilanteEspacio,
    _ejecutar_ffmpeg_con_progreso,
    estimar_tamano_descarga,
    estimar_tamanos,
)

URL = "https://www.youtube.com/watch?v=jNQXAC9IVRw"


# --------------------------------------------------------------------------
# Seguimiento de FFmpeg
# --------------------------------------------------------------------------
def test_seguimiento_emite_inicio_progreso_y_fin():
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(
        al_progreso=recibidos.append,
        duracion_recorte=None,
    )
    seguimiento.al_postprocesar(
        {
            "status": "started",
            "postprocessor": "Merger",
            "info_dict": {"duration": 7200, "filepath": "x.mp4"},
        }
    )
    seguimiento.procesar_bloque_ffmpeg(
        {"out_time_us": "3600000000", "speed": "2.0x", "progress": "continue"}
    )
    seguimiento.procesar_bloque_ffmpeg(
        {"out_time_us": "7200000000", "speed": "2.0x", "progress": "end"}
    )
    seguimiento.al_postprocesar({"status": "finished", "postprocessor": "Merger"})

    assert [r["fase"] for r in recibidos] == ["inicio", "progreso", "progreso", "fin"]
    assert recibidos[0]["status"] == "postprocessing"
    assert recibidos[0]["postprocessor"] == "Merger"
    progreso = recibidos[1]
    assert progreso["percent"] == pytest.approx(50.0)
    assert progreso["duracion"] == 7200
    assert progreso["out_time"] == pytest.approx(3600.0)
    assert progreso["speed"] == pytest.approx(2.0)
    assert progreso["eta"] == pytest.approx(1800.0)
    assert recibidos[2]["percent"] == pytest.approx(100.0)
    assert recibidos[2]["eta"] == pytest.approx(0.0)


def test_seguimiento_usa_duracion_del_recorte():
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(
        al_progreso=recibidos.append, duracion_recorte=600.0
    )
    seguimiento.al_postprocesar(
        {
            "status": "started",
            "postprocessor": "Merger",
            "info_dict": {"duration": 7200},
        }
    )
    seguimiento.procesar_bloque_ffmpeg({"out_time_ms": "300000000"})
    assert recibidos[1]["duracion"] == 600.0
    assert recibidos[1]["percent"] == pytest.approx(50.0)


def test_seguimiento_parsea_out_time_de_texto():
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(al_progreso=recibidos.append)
    seguimiento.al_postprocesar(
        {"status": "started", "postprocessor": "Merger", "info_dict": {"duration": 100}}
    )
    seguimiento.procesar_bloque_ffmpeg({"out_time": "00:00:25.500000"})
    assert recibidos[1]["percent"] == pytest.approx(25.5)


def test_seguimiento_sin_duracion_no_inventa_porcentaje():
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(al_progreso=recibidos.append)
    seguimiento.al_postprocesar(
        {"status": "started", "postprocessor": "Metadata", "info_dict": {}}
    )
    seguimiento.procesar_bloque_ffmpeg({"out_time_us": "1000000", "speed": "N/A"})
    assert "percent" not in recibidos[1]
    assert "speed" not in recibidos[1]


def test_seguimiento_cancelado_aborta_al_iniciar_posprocesador():
    evento = threading.Event()
    evento.set()
    seguimiento = _SeguimientoFFmpeg(cancelacion=evento)
    with pytest.raises(DescargaCancelada):
        seguimiento.al_postprocesar(
            {"status": "started", "postprocessor": "Merger", "info_dict": {}}
        )


def test_posprocesador_ignora_progreso_si_se_cancela():
    evento = threading.Event()
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(al_progreso=recibidos.append, cancelacion=evento)
    evento.set()
    seguimiento.procesar_bloque_ffmpeg({"out_time_us": "1000000"})
    assert recibidos == []


# --------------------------------------------------------------------------
# Ejecución de FFmpeg con progreso y cancelación
# --------------------------------------------------------------------------
class _Flujo:
    def __init__(self, lineas):
        self._lineas = list(lineas)
        self.cerrado = False

    def __iter__(self):
        return iter(self._lineas)

    def close(self):
        self.cerrado = True


def _crear_popen_falso(salida, error=("log\n",), auto_termina=True):
    class ProcesoFalso:
        creado = None

        def __init__(self, cmd, **kwargs):
            ProcesoFalso.creado = self
            self.cmd = list(cmd)
            self.kwargs = kwargs
            self.returncode = 0
            self.killed = False
            self.stdin = _Flujo([])
            self.stdout = _Flujo(salida)
            self.stderr = _Flujo(error)

        def wait(self, timeout=None):
            if self.killed:
                self.returncode = -9
                return -9
            if auto_termina:
                return 0
            raise subprocess.TimeoutExpired(self.cmd, timeout)

        def kill(self, *, timeout=0):
            self.killed = True

    return ProcesoFalso


def test_ffmpeg_recibe_progress_y_devuelve_salida(tmp_path):
    recibidos = []
    seguimiento = _SeguimientoFFmpeg(al_progreso=recibidos.append)
    seguimiento.al_postprocesar(
        {"status": "started", "postprocessor": "Merger", "info_dict": {"duration": 100}}
    )
    salida = [
        "out_time_us=50000000\n",
        "speed=2.0x\n",
        "progress=continue\n",
        "progress=end\n",
    ]
    proceso_falso = _crear_popen_falso(salida)
    stdout, stderr, codigo = _ejecutar_ffmpeg_con_progreso(
        proceso_falso,
        ["ffmpeg", "-y", "entrada.mp4", "salida.mp4"],
        seguimiento,
        text=True,
    )
    assert codigo == 0
    assert stderr == "log\n"
    assert "out_time_us=50000000" in stdout
    # Se inyectan -progress pipe:1 y -nostats antes del resto de argumentos.
    assert proceso_falso.creado.cmd[:4] == ["ffmpeg", "-progress", "pipe:1", "-nostats"]
    assert proceso_falso.creado.cmd[4:] == ["-y", "entrada.mp4", "salida.mp4"]
    assert any(r.get("percent") == pytest.approx(50.0) for r in recibidos)


def test_ffmpeg_cancelado_mata_proceso_y_borra_salida(tmp_path):
    evento = threading.Event()
    evento.set()
    seguimiento = _SeguimientoFFmpeg(cancelacion=evento)
    parcial = tmp_path / "Video [id].temp.mp4"
    parcial.write_bytes(b"incompleto")
    proceso_falso = _crear_popen_falso([], auto_termina=False)
    with pytest.raises(DescargaCancelada):
        _ejecutar_ffmpeg_con_progreso(
            proceso_falso,
            ["ffmpeg", "-y", "entrada.mp4", str(parcial)],
            seguimiento,
            text=True,
        )
    assert proceso_falso.creado.killed is True
    assert not parcial.exists()


def test_ffmpeg_se_cancela_mientras_sigue_en_marcha(tmp_path):
    evento = threading.Event()
    seguimiento = _SeguimientoFFmpeg(cancelacion=evento)
    proceso_falso = _crear_popen_falso([], auto_termina=False)

    def cancelar_pronto():
        evento.set()

    hilo = threading.Timer(0.15, cancelar_pronto)
    hilo.start()
    try:
        with pytest.raises(DescargaCancelada):
            _ejecutar_ffmpeg_con_progreso(
                proceso_falso,
                ["ffmpeg", "-y", "entrada.mp4", str(tmp_path / "salida.mp4")],
                seguimiento,
                text=True,
            )
    finally:
        hilo.cancel()
    assert proceso_falso.creado.killed is True


def test_popen_instrumentado_deja_pasar_ffprobe(tmp_path):
    llamadas = []

    class PopenOriginal:
        @classmethod
        def run(cls, cmd, *args, **kwargs):
            llamadas.append(cmd)
            return "out", "err", 0

    seguimiento = _SeguimientoFFmpeg()
    instrumentado = downloader._crear_popen_instrumentado(PopenOriginal, seguimiento)
    assert instrumentado.run(["ffprobe", "-v", "quiet", "x"]) == ("out", "err", 0)
    assert llamadas == [["ffprobe", "-v", "quiet", "x"]]


# --------------------------------------------------------------------------
# Vigilante de espacio durante la descarga
# --------------------------------------------------------------------------
def _disco(libre):
    return SimpleNamespace(total=libre * 3, used=libre * 2, free=libre)


def test_vigilante_aborta_si_no_hay_espacio(monkeypatch, tmp_path):
    monkeypatch.setattr(downloader.shutil, "disk_usage", lambda _ruta: _disco(10))
    vigilante = _VigilanteEspacio(intervalo=0)
    estado = {
        "status": "downloading",
        "total_bytes": 500,
        "downloaded_bytes": 0,
        "tmpfilename": str(tmp_path / "video.f137.mp4.part"),
    }
    with pytest.raises(EspacioInsuficiente):
        vigilante(estado)


def test_vigilante_permite_si_hay_espacio_suficiente(monkeypatch, tmp_path):
    monkeypatch.setattr(
        downloader.shutil, "disk_usage",
        lambda _ruta: _disco(10 * 1024 * 1024 * 1024),
    )
    vigilante = _VigilanteEspacio(intervalo=0)
    estado = {
        "status": "downloading",
        "total_bytes": 2 * 1024 * 1024 * 1024,
        "downloaded_bytes": 0,
        "tmpfilename": str(tmp_path / "video.f137.mp4.part"),
    }
    vigilante(estado)  # no lanza


def test_vigilante_ignora_estados_sin_tamano(monkeypatch, tmp_path):
    def prohibido(_ruta):
        raise AssertionError("No debería consultar el disco sin tamaño total")

    monkeypatch.setattr(downloader.shutil, "disk_usage", prohibido)
    vigilante = _VigilanteEspacio(intervalo=0)
    vigilante({"status": "finished"})
    vigilante({"status": "downloading", "downloaded_bytes": 100})


def test_espacio_union_aborta_si_no_alcanza(monkeypatch, tmp_path):
    archivo = tmp_path / "video.f137.mp4"
    archivo.write_bytes(b"x" * 2048)
    monkeypatch.setattr(downloader.shutil, "disk_usage", lambda _ruta: _disco(1024))
    seguimiento = _SeguimientoFFmpeg()
    info = {
        "duration": 100,
        "filepath": str(tmp_path / "final.mp4"),
        "__files_to_merge": [str(archivo)],
    }
    with pytest.raises(EspacioInsuficiente):
        seguimiento.al_postprocesar(
            {"status": "started", "postprocessor": "Merger", "info_dict": info}
        )


# --------------------------------------------------------------------------
# Estimación de tamaño
# --------------------------------------------------------------------------
def _info_ejemplo():
    return {
        "titulo": "Video largo",
        "canal": "Canal",
        "duracion": 7200,
        "subtitulos": [],
        "automaticos": [],
        "tamanos": {
            "360": 500_000_000,
            "720": 2_200_000_000,
            "1080": 4_200_000_000,
            "1440": 4_200_000_000,
            "2160": 4_200_000_000,
            "best": 4_200_000_000,
            "audio": 200_000_000,
        },
    }


FORMATOS = [
    {"height": 1080, "vcodec": "avc1.640028", "acodec": "none", "filesize": 4_000_000_000},
    {"height": 1080, "vcodec": "vp9", "acodec": "none", "filesize": 3_000_000_000},
    {"height": 720, "vcodec": "avc1.4d401f", "acodec": "none", "filesize": 2_000_000_000},
    {"height": 360, "vcodec": "avc1.4d401e", "acodec": "mp4a.40.2", "filesize": 500_000_000},
    {"vcodec": "none", "acodec": "mp4a.40.2", "filesize": 200_000_000},
    {"vcodec": "none", "acodec": "opus", "tbr": 160},
]


def test_estimar_tamanos_elige_avc1_y_audio_mp4a():
    tamanos = estimar_tamanos({"duration": 7200, "formats": FORMATOS})
    assert tamanos["360"] == 500_000_000  # solo hay progresivo a 360p
    assert tamanos["720"] == 2_200_000_000
    assert tamanos["1080"] == 4_200_000_000  # prefiere H.264 sobre VP9
    assert tamanos["2160"] == 4_200_000_000
    assert tamanos["best"] == 4_200_000_000
    assert tamanos["audio"] == 200_000_000


def test_estimar_tamanos_usa_tbr_por_duracion():
    formatos = [
        {"height": 1080, "vcodec": "avc1", "acodec": "none", "tbr": 4000},
        {"vcodec": "none", "acodec": "mp4a.40.2", "tbr": 128},
    ]
    tamanos = estimar_tamanos({"duration": 1000, "formats": formatos})
    assert tamanos["1080"] == int((4000 + 128) * 1000 / 8 * 1000)


def test_estimar_tamanos_sin_formatos():
    tamanos = estimar_tamanos({"duration": 10})
    assert all(valor is None for valor in tamanos.values())


def test_estimar_tamano_video_audio_y_recorte():
    info = _info_ejemplo()
    assert estimar_tamano_descarga(info, "video", "1080") == 4_200_000_000
    assert estimar_tamano_descarga(info, "audio", "1080", "mp3", "192") == int(
        7200 * 192 * 1000 / 8
    )
    assert estimar_tamano_descarga(info, "audio", "1080", "wav", "192") == (
        7200 * 44100 * 2 * 2
    )
    recortado = estimar_tamano_descarga(
        info, "video", "1080", recorte=("00:00:00", "01:00:00")
    )
    assert recortado == 2_100_000_000
    assert estimar_tamano_descarga(info, "subtitulos", "1080") is None


def test_estimar_tamano_audio_sin_duracion():
    info = _info_ejemplo()
    info["duracion"] = None
    assert estimar_tamano_descarga(info, "audio", "1080", "mp3", "192") is None


# --------------------------------------------------------------------------
# Interfaz: mensajes de posprocesado
# --------------------------------------------------------------------------
class _UiFalsa:
    def __init__(self):
        self.barra = {"value": 0}
        self.estados = []

    def _mostrar_estado(self, texto, tipo="normal"):
        self.estados.append((texto, tipo))

    def _aplicar_postprocesado(self, datos):
        ui.Aplicacion._aplicar_postprocesado(self, datos)


def test_ui_muestra_inicio_y_fin_del_posprocesado():
    falsa = _UiFalsa()
    ui.Aplicacion._aplicar_progreso(
        falsa,
        {"status": "postprocessing", "postprocessor": "Merger", "fase": "inicio"},
    )
    assert falsa.barra["value"] == 0
    assert "Uniendo video y audio" in falsa.estados[-1][0]

    ui.Aplicacion._aplicar_progreso(
        falsa,
        {"status": "postprocessing", "postprocessor": "Merger", "fase": "fin"},
    )
    assert falsa.barra["value"] == 100
    assert "final" in falsa.estados[-1][0]


def test_ui_muestra_porcentaje_velocidad_y_eta_de_ffmpeg():
    falsa = _UiFalsa()
    ui.Aplicacion._aplicar_progreso(
        falsa,
        {
            "status": "postprocessing",
            "postprocessor": "Merger",
            "fase": "progreso",
            "percent": 42.5,
            "out_time": 3060.0,
            "duracion": 7200.0,
            "speed": 1.8,
            "eta": 2300.0,
        },
    )
    assert falsa.barra["value"] == pytest.approx(42.5)
    texto = falsa.estados[-1][0]
    assert "Uniendo video y audio" in texto
    assert "42.5%" in texto
    assert "51:00 / 2:00:00" in texto
    assert "1.8x" in texto
    assert "faltan 38:20" in texto


def test_ui_finished_no_marca_100_antes_de_tiempo():
    falsa = _UiFalsa()
    falsa.barra["value"] = 35
    ui.Aplicacion._aplicar_progreso(falsa, {"status": "finished"})
    assert falsa.barra["value"] == 35
    assert "preparando" in falsa.estados[-1][0].lower()


def test_etiqueta_postprocesador_conocido_y_desconocido():
    assert "Uniendo" in ui.etiqueta_postprocesador("Merger")
    assert "Convirtiendo el audio" in ui.etiqueta_postprocesador("ExtractAudio")
    assert "FFmpeg" in ui.etiqueta_postprocesador("PosprocesadorRaro")


def test_clasificar_error_de_espacio_insuficiente():
    error = downloader._clasificar_error(
        "ERROR: No hay espacio suficiente en disco para completar la descarga"
    )
    assert isinstance(error, EspacioInsuficiente)
