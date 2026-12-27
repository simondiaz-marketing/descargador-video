"""Ventana principal de la aplicación (Tkinter + ttk, tema oscuro).

La descarga corre en un hilo aparte. El hilo nunca toca widgets: deja mensajes
en una cola que el hilo principal consume con ``after()``.
"""

from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import uuid
import webbrowser
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app import actualizaciones, config, historial, registro
from app.downloader import (
    DescargaCancelada,
    ErrorDescarga,
    SubtitulosNoDisponibles,
    _segundos,
    descargar,
    estimar_tamano_descarga,
    obtener_info,
    url_valida,
)

# Paleta tomada de ui-ref.png.
FONDO = "#111317"
CAMPO = "#1f2430"
BORDE = "#333b4d"
TEXTO = "#f2f4fa"
TENUE = "#9aa2b6"
MORADO = "#7d5fff"
MORADO_CLARO = "#8d72ff"
MORADO_OSCURO = "#6a4bf0"
DESHABILITADO = "#191e28"
VERDE = "#17b67e"
VERDE_TEXTO = "#2fd08a"
ROJO_TEXTO = "#ff6b6b"

ESPACIO_MINIMO = 200 * 1024 * 1024  # 200 MiB

# Mensajes que el hilo de descarga/previa envía a la cola.
PROGRESO = "progreso"
ERROR = "error"
FIN = "fin"
CANCELADA = "cancelada"
INFO = "info"
INFO_ERROR = "info_error"
AVISO_SUBS = "aviso_subs"
ACTUALIZACION = "actualizacion"


def aplicar_estilo(raiz: tk.Tk) -> ttk.Style:
    """Configura el tema oscuro sobre ``clam`` (permite colores en Windows)."""
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    raiz.configure(bg=FONDO)

    estilo.configure(".", background=FONDO, foreground=TEXTO, font=("Segoe UI", 10))
    estilo.configure("TFrame", background=FONDO)
    estilo.configure("TLabel", background=FONDO, foreground=TENUE)
    estilo.configure("Estado.TLabel", background=FONDO, foreground=TENUE)
    estilo.configure("EstadoOk.TLabel", background=FONDO, foreground=VERDE_TEXTO)
    estilo.configure("EstadoError.TLabel", background=FONDO, foreground=ROJO_TEXTO)
    estilo.configure("Info.TLabel", background=FONDO, foreground=TENUE, font=("Segoe UI", 9))
    estilo.configure("Pie.TLabel", background=FONDO, foreground="#5f677a", font=("Segoe UI", 8))

    estilo.configure(
        "TEntry",
        fieldbackground=CAMPO,
        foreground=TEXTO,
        insertcolor=TEXTO,
        bordercolor=BORDE,
        lightcolor=BORDE,
        darkcolor=BORDE,
        padding=(8, 7),
    )
    estilo.map(
        "TEntry",
        fieldbackground=[("disabled", DESHABILITADO), ("readonly", CAMPO)],
        foreground=[("disabled", TENUE)],
    )

    estilo.configure(
        "TCombobox",
        fieldbackground=CAMPO,
        background=CAMPO,
        foreground=TEXTO,
        arrowcolor=TENUE,
        bordercolor=BORDE,
        lightcolor=BORDE,
        darkcolor=BORDE,
        padding=(8, 5),
    )
    estilo.map(
        "TCombobox",
        fieldbackground=[("disabled", DESHABILITADO), ("readonly", CAMPO)],
        foreground=[("disabled", TENUE), ("readonly", TEXTO)],
        arrowcolor=[("disabled", "#4a5164")],
        selectbackground=[("readonly", CAMPO)],
        selectforeground=[("readonly", TEXTO)],
    )
    raiz.option_add("*TCombobox*Listbox.background", CAMPO)
    raiz.option_add("*TCombobox*Listbox.foreground", TEXTO)
    raiz.option_add("*TCombobox*Listbox.selectBackground", MORADO)
    raiz.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    # Radios con aspecto de píldora: sin indicador, solo texto centrado.
    estilo.layout(
        "Pildora.TRadiobutton",
        [
            (
                "Radiobutton.padding",
                {
                    "sticky": "nswe",
                    "children": [("Radiobutton.label", {"sticky": "nswe"})],
                },
            )
        ],
    )
    estilo.configure(
        "Pildora.TRadiobutton",
        background=CAMPO,
        foreground=TENUE,
        padding=(16, 7),
        borderwidth=0,
        relief="flat",
        anchor="center",
        font=("Segoe UI", 10),
    )
    estilo.map(
        "Pildora.TRadiobutton",
        background=[
            ("selected", "disabled", "#3b3557"),
            ("selected", "active", MORADO_CLARO),
            ("selected", MORADO),
            ("disabled", DESHABILITADO),
            ("active", "#283044"),
            ("!selected", CAMPO),
        ],
        foreground=[
            ("selected", "disabled", "#a39cc4"),
            ("selected", "#ffffff"),
            ("disabled", "#5a6176"),
            ("!selected", TENUE),
        ],
    )

    # Casilla propia: sin indicador nativo; la imagen la dibuja el label.
    estilo.layout(
        "Casilla.TCheckbutton",
        [
            (
                "Checkbutton.padding",
                {
                    "sticky": "nswe",
                    "children": [("Checkbutton.label", {"sticky": "nswe"})],
                },
            )
        ],
    )
    estilo.configure(
        "Casilla.TCheckbutton",
        background=FONDO,
        foreground=TEXTO,
        padding=0,
        borderwidth=0,
        font=("Segoe UI", 10),
    )
    estilo.map(
        "Casilla.TCheckbutton",
        background=[("active", FONDO)],
        foreground=[("disabled", TENUE)],
    )

    estilo.configure(
        "Descargar.TButton",
        background=MORADO,
        foreground="#ffffff",
        font=("Segoe UI", 11, "bold"),
        borderwidth=0,
        focusthickness=0,
        padding=(10, 10),
        relief="flat",
        anchor="center",
    )
    estilo.map(
        "Descargar.TButton",
        background=[
            ("disabled", "#3b3557"),
            ("pressed", MORADO_OSCURO),
            ("active", MORADO_CLARO),
        ],
        foreground=[("disabled", "#a39cc4")],
    )

    estilo.configure(
        "Secundario.TButton",
        background=CAMPO,
        foreground=TEXTO,
        bordercolor=BORDE,
        lightcolor=CAMPO,
        darkcolor=CAMPO,
        padding=(14, 7),
        relief="flat",
    )
    estilo.map(
        "Secundario.TButton",
        background=[
            ("disabled", "#1b202c"),
            ("pressed", "#252b3a"),
            ("active", "#2a3142"),
        ],
        foreground=[("disabled", "#737b90")],
        bordercolor=[("disabled", "#2b3242")],
    )

    estilo.configure(
        "Enlace.TButton",
        background=FONDO,
        foreground=TENUE,
        bordercolor=FONDO,
        lightcolor=FONDO,
        darkcolor=FONDO,
        padding=(6, 4),
        relief="flat",
        font=("Segoe UI", 9),
    )
    estilo.map(
        "Enlace.TButton",
        background=[("active", CAMPO)],
        foreground=[("active", TEXTO)],
    )

    estilo.configure(
        "Verde.Horizontal.TProgressbar",
        troughcolor=CAMPO,
        background=VERDE,
        darkcolor=VERDE,
        lightcolor=VERDE,
        bordercolor=FONDO,
        thickness=18,
        borderwidth=0,
    )

    estilo.configure(
        "Treeview",
        background=CAMPO,
        fieldbackground=CAMPO,
        foreground=TEXTO,
        bordercolor=BORDE,
        lightcolor=BORDE,
        darkcolor=BORDE,
        rowheight=24,
        borderwidth=0,
    )
    estilo.map(
        "Treeview",
        background=[("selected", MORADO)],
        foreground=[("selected", "#ffffff")],
    )
    estilo.configure(
        "Peligro.TButton",
        background=CAMPO,
        foreground=ROJO_TEXTO,
        bordercolor=BORDE,
        lightcolor=CAMPO,
        darkcolor=CAMPO,
        padding=(12, 6),
        relief="flat",
        font=("Segoe UI", 9),
    )
    estilo.map(
        "Peligro.TButton",
        background=[("disabled", DESHABILITADO), ("active", "#362229")],
        foreground=[("disabled", "#5a6176"), ("active", "#ff8a8a")],
    )

    estilo.configure(
        "Treeview.Heading",
        background=FONDO,
        foreground=TENUE,
        relief="flat",
        bordercolor=FONDO,
        lightcolor=FONDO,
        darkcolor=FONDO,
        font=("Segoe UI", 9),
    )
    estilo.map(
        "Treeview.Heading",
        background=[("active", CAMPO)],
        foreground=[("active", TEXTO)],
    )

    estilo.configure(
        "Vertical.TScrollbar",
        background=CAMPO,
        troughcolor=FONDO,
        bordercolor=FONDO,
        arrowcolor=TENUE,
        lightcolor=CAMPO,
        darkcolor=CAMPO,
    )
    estilo.map(
        "Vertical.TScrollbar",
        background=[("active", "#2e364a"), ("pressed", MORADO)],
        arrowcolor=[("active", TEXTO)],
    )

    estilo.configure("Seccion.TLabel", background=FONDO, foreground=TEXTO, font=("Segoe UI", 9, "bold"))
    return estilo


def _mezclar_color(origen: str, destino: str, t: float) -> str:
    """Interpola dos colores hex (#rrggbb); t=0 origen, t=1 destino."""
    t = max(0.0, min(1.0, t))
    a = [int(origen[i : i + 2], 16) for i in (1, 3, 5)]
    b = [int(destino[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _segundos_o_nada(texto: str) -> int | None:
    try:
        return _segundos(texto)
    except (ValueError, AttributeError):
        return None


ETIQUETAS_POSTPROCESADOR = {
    "Merger": "Uniendo video y audio con FFmpeg",
    "ExtractAudio": "Convirtiendo el audio con FFmpeg",
    "VideoConvertor": "Convirtiendo el video con FFmpeg",
    "Remuxer": "Reempaquetando el video",
    "Metadata": "Añadiendo metadatos",
    "EmbedThumbnail": "Incrustando la portada",
    "ThumbnailsConvertor": "Convirtiendo la miniatura",
    "EmbedSubtitle": "Incrustando los subtítulos",
    "SubtitlesConvertor": "Convirtiendo los subtítulos",
    "FixupM4a": "Ajustando el audio",
    "FixupM3u8": "Ajustando el video",
    "FixupStretched": "Ajustando la proporción del video",
    "FixupTimestamp": "Ajustando las marcas de tiempo",
    "FixupDuration": "Ajustando la duración",
    "MoveFilesAfterDownload": "Moviendo los archivos descargados",
}


def etiqueta_postprocesador(nombre: str) -> str:
    """Texto en español para el posprocesador de yt-dlp en curso."""
    return ETIQUETAS_POSTPROCESADOR.get(nombre, "Procesando archivo con FFmpeg")


def _mmss(segundos: float) -> str:
    total = max(0, int(round(segundos)))
    horas, resto = divmod(total, 3600)
    minutos, segs = divmod(resto, 60)
    if horas:
        return f"{horas}:{minutos:02d}:{segs:02d}"
    return f"{minutos:02d}:{segs:02d}"


class LineaTiempo(tk.Canvas):
    """Línea temporal de la duración del video con dos manejadores de recorte."""

    def __init__(self, padre, var_inicio: tk.StringVar, var_fin: tk.StringVar):
        super().__init__(
            padre, height=58, background=FONDO, highlightthickness=0, cursor="hand2"
        )
        self.var_inicio = var_inicio
        self.var_fin = var_fin
        self.duracion = 0.0
        self.habilitada = False
        self._arrastrando: str | None = None
        self.bind("<Configure>", lambda _e: self._dibujar())
        self.bind("<Button-1>", self._pulsar)
        self.bind("<B1-Motion>", self._arrastrar)
        self.bind("<ButtonRelease-1>", self._soltar)
        self.var_inicio.trace_add("write", self._al_cambiar_texto)
        self.var_fin.trace_add("write", self._al_cambiar_texto)

    def establecer_duracion(self, duracion) -> None:
        """Carga la duración del video y reinicia el tramo a [0, duración]."""
        try:
            valor = float(duracion)
        except (TypeError, ValueError):
            valor = 0.0
        self.duracion = valor if valor > 0 else 0.0
        if self.duracion:
            self.var_inicio.set("00:00")
            self.var_fin.set(_mmss(self.duracion))
        self._dibujar()

    def limpiar(self) -> None:
        self.duracion = 0.0
        self._dibujar()

    def configurar_habilitada(self, habilitada: bool) -> None:
        self.habilitada = bool(habilitada)
        self.configure(cursor="hand2" if self.habilitada else "")
        self._dibujar()

    def _coords(self):
        ancho = max(self.winfo_width(), 240)
        return 14, ancho - 14, ancho

    def _a_x(self, segundos: float) -> float:
        x0, x1, _ = self._coords()
        if self.duracion <= 0:
            return x0
        return x0 + (x1 - x0) * max(0.0, min(self.duracion, segundos)) / self.duracion

    def _a_segundos(self, x: float) -> float:
        x0, x1, _ = self._coords()
        if self.duracion <= 0 or x1 <= x0:
            return 0.0
        return max(0.0, min(self.duracion, (x - x0) / (x1 - x0) * self.duracion))

    def _valores(self) -> tuple[float, float]:
        inicio = _segundos_o_nada(self.var_inicio.get())
        fin = _segundos_o_nada(self.var_fin.get())
        tope = self.duracion or 0.0
        inicio = 0.0 if inicio is None else max(0.0, min(tope or inicio, inicio))
        fin = (tope or inicio) if fin is None else max(inicio, min(tope or fin, fin))
        return float(inicio), float(fin)

    def _al_cambiar_texto(self, *_args) -> None:
        if self._arrastrando is None:
            self._dibujar()

    def _pulsar(self, evento) -> None:
        if not self.habilitada or self.duracion <= 0:
            return
        inicio, fin = self._valores()
        x_ini, x_fin = self._a_x(inicio), self._a_x(fin)
        self._arrastrando = (
            "inicio" if abs(evento.x - x_ini) <= abs(evento.x - x_fin) else "fin"
        )
        self._mover(evento.x)

    def _arrastrar(self, evento) -> None:
        if self._arrastrando:
            self._mover(evento.x)

    def _soltar(self, _evento) -> None:
        self._arrastrando = None
        self._dibujar()

    def _mover(self, x: float) -> None:
        segundos = self._a_segundos(x)
        inicio, fin = self._valores()
        margen = min(1.0, self.duracion / 2)
        if self._arrastrando == "inicio":
            inicio = max(0.0, min(segundos, fin - margen))
            self.var_inicio.set(_mmss(inicio))
        else:
            fin = min(self.duracion, max(segundos, inicio + margen))
            self.var_fin.set(_mmss(fin))
        self._dibujar()

    def _dibujar(self) -> None:
        self.delete("all")
        x0, x1, _ = self._coords()
        y = 40
        activo = self.habilitada and self.duracion > 0
        color_pista = "#3a4255" if activo else "#2a3040"
        self.create_line(x0, y, x1, y, fill=color_pista, width=8, capstyle="round")
        if not activo:
            texto = (
                "Pega una URL para cargar la duración del video"
                if not self.duracion
                else "Marca «Recortar» para elegir el tramo"
            )
            self.create_text(
                (x0 + x1) / 2,
                y - 22,
                text=texto,
                fill="#6b7388",
                font=("Segoe UI", 8),
            )
            return
        inicio, fin = self._valores()
        xi, xf = self._a_x(inicio), self._a_x(fin)
        if xf - xi > 2:
            self.create_line(xi, y, xf, y, fill=MORADO, width=8, capstyle="round")
        for x, arrastrando in (
            (xi, self._arrastrando == "inicio"),
            (xf, self._arrastrando == "fin"),
        ):
            relleno = MORADO_CLARO if arrastrando else "#ffffff"
            self.create_oval(
                x - 7, y - 7, x + 7, y + 7, fill=relleno, outline=MORADO, width=2
            )
            self.create_oval(x - 2, y - 2, x + 2, y + 2, fill=MORADO, outline="")
        self.create_text(
            max(x0, xi), 10, text=_mmss(inicio), fill=TEXTO, font=("Segoe UI", 8), anchor="w"
        )
        self.create_text(
            min(x1, xf), 10, text=_mmss(fin), fill=TEXTO, font=("Segoe UI", 8), anchor="e"
        )
        self.create_text(
            x0, y + 15, text="00:00", fill="#5f677a", font=("Segoe UI", 7), anchor="w"
        )
        self.create_text(
            x1,
            y + 15,
            text=_mmss(self.duracion),
            fill="#5f677a",
            font=("Segoe UI", 7),
            anchor="e",
        )


class VentanaHistorial(tk.Toplevel):
    """Ventana de historial al estilo de Chromium (búsqueda, fechas y acciones)."""

    def __init__(
        self,
        raiz: tk.Tk,
        entradas: list[dict],
        *,
        al_abrir,
        al_quitar,
        al_limpiar,
        al_copiar_url,
        al_cerrar,
    ) -> None:
        super().__init__(raiz)
        self.title(f"Historial — {config.APP_NAME}")
        self.configure(bg=FONDO)
        self.geometry("760x560")
        self.minsize(640, 420)
        self.transient(raiz)
        try:
            self.iconbitmap(str(config.ruta_recurso("assets", "icon.ico")))
        except tk.TclError:
            pass

        self._entradas = list(entradas)
        self._al_abrir = al_abrir
        self._al_quitar = al_quitar
        self._al_limpiar = al_limpiar
        self._al_copiar_url = al_copiar_url
        self._al_cerrar = al_cerrar
        self._menu_fila: tk.Menu | None = None
        self.consulta = tk.StringVar()

        self._construir()
        self.consulta.trace_add("write", lambda *_a: self._renderizar())
        self.bind("<Escape>", lambda _e: self._cerrar())
        self.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._renderizar()
        self.entrada_busqueda.focus_set()

    def _construir(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        # Cabecera estilo Chromium: título + buscador + borrar historial
        cabecera = tk.Frame(self, bg=CAMPO, highlightbackground=BORDE, highlightthickness=1)
        cabecera.grid(row=0, column=0, sticky="ew")
        cabecera.columnconfigure(1, weight=1)

        tk.Label(
            cabecera,
            text="Historial",
            bg=CAMPO,
            fg=TEXTO,
            font=("Segoe UI", 13, "bold"),
        ).grid(row=0, column=0, padx=(18, 16), pady=12, sticky="w")

        marco_busqueda = tk.Frame(
            cabecera, bg=FONDO, highlightbackground=BORDE, highlightthickness=1
        )
        marco_busqueda.grid(row=0, column=1, sticky="ew", padx=(0, 16), pady=10)
        marco_busqueda.columnconfigure(1, weight=1)
        tk.Label(marco_busqueda, text="⌕", bg=FONDO, fg=TENUE, font=("Segoe UI", 11)).grid(
            row=0, column=0, padx=(10, 4)
        )
        self.entrada_busqueda = tk.Entry(
            marco_busqueda,
            textvariable=self.consulta,
            bg=FONDO,
            fg=TEXTO,
            insertbackground=TEXTO,
            relief="flat",
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.entrada_busqueda.grid(row=0, column=1, sticky="ew", ipady=6)
        self.boton_limpiar_busqueda = tk.Button(
            marco_busqueda,
            text="✕",
            command=lambda: self.consulta.set(""),
            bg=FONDO,
            fg=TENUE,
            activebackground=CAMPO,
            activeforeground=TEXTO,
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            font=("Segoe UI", 9),
            padx=8,
        )

        self.boton_borrar_todo = ttk.Button(
            cabecera,
            text="Borrar historial",
            command=self._confirmar_limpiar,
            style="Peligro.TButton",
            cursor="hand2",
        )
        self.boton_borrar_todo.grid(row=0, column=2, padx=(0, 18), pady=10, sticky="e")

        # Cuerpo desplazable
        cuerpo = tk.Frame(self, bg=FONDO)
        cuerpo.grid(row=1, column=0, sticky="nsew")
        cuerpo.columnconfigure(0, weight=1)
        cuerpo.rowconfigure(0, weight=1)

        self.lienzo = tk.Canvas(cuerpo, bg=FONDO, highlightthickness=0, borderwidth=0)
        self.lienzo.grid(row=0, column=0, sticky="nsew")
        barra = ttk.Scrollbar(cuerpo, orient="vertical", command=self.lienzo.yview)
        barra.grid(row=0, column=1, sticky="ns")
        self.lienzo.configure(yscrollcommand=barra.set)

        self.contenido = tk.Frame(self.lienzo, bg=FONDO, padx=24, pady=16)
        self._id_ventana = self.lienzo.create_window(
            (0, 0), window=self.contenido, anchor="nw"
        )
        self.contenido.bind(
            "<Configure>",
            lambda _e: self.lienzo.configure(scrollregion=self.lienzo.bbox("all")),
        )
        self.lienzo.bind(
            "<Configure>",
            lambda e: self.lienzo.itemconfigure(self._id_ventana, width=e.width),
        )
        self.bind("<MouseWheel>", self._al_rueda)

    def _al_rueda(self, evento) -> None:
        if self.lienzo.bbox("all"):
            self.lienzo.yview_scroll(int(-1 * (evento.delta / 120)), "units")

    def _confirmar_limpiar(self) -> None:
        if not self._entradas:
            return
        confirmar = messagebox.askyesno(
            "Borrar historial",
            "¿Seguro que quieres borrar todo el historial de descargas?\n\n"
            "Los archivos descargados no se eliminarán.",
            parent=self,
        )
        if confirmar:
            self._al_limpiar()

    def refrescar(self, entradas: list[dict]) -> None:
        self._entradas = list(entradas)
        self._renderizar()

    def _renderizar(self) -> None:
        consulta = self.consulta.get().strip()
        if consulta:
            self.boton_limpiar_busqueda.grid(row=0, column=2, sticky="ns")
        else:
            self.boton_limpiar_busqueda.grid_remove()

        self.boton_borrar_todo.state(["!disabled"] if self._entradas else ["disabled"])

        for hijo in self.contenido.winfo_children():
            hijo.destroy()
        self.contenido.columnconfigure(0, weight=1)

        filtradas = _filtrar_historial(self._entradas, consulta)
        if not filtradas:
            texto = (
                f"No se encontraron resultados para «{consulta}»."
                if consulta
                else "No hay descargas en el historial."
            )
            tk.Label(
                self.contenido,
                text=texto,
                bg=FONDO,
                fg=TENUE,
                font=("Segoe UI", 10),
                pady=40,
            ).grid(row=0, column=0, sticky="ew")
            return

        grupos = _agrupar_historial(filtradas)
        fila_grid = 0
        for etiqueta, items in grupos:
            tarjeta = tk.Frame(
                self.contenido,
                bg=CAMPO,
                highlightbackground=BORDE,
                highlightthickness=1,
            )
            tarjeta.grid(row=fila_grid, column=0, sticky="ew", pady=(0, 16))
            tarjeta.columnconfigure(0, weight=1)

            tk.Label(
                tarjeta,
                text=etiqueta,
                bg=CAMPO,
                fg=TEXTO,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                padx=16,
                pady=10,
            ).grid(row=0, column=0, sticky="ew")

            tk.Frame(tarjeta, bg=BORDE, height=1).grid(row=1, column=0, sticky="ew")

            for pos, (indice, entrada) in enumerate(items):
                self._crear_fila(tarjeta, pos + 2, indice, entrada)
            fila_grid += 1

        self.lienzo.yview_moveto(0)

    def _crear_fila(
        self, padre: tk.Frame, fila_grid: int, indice: int, entrada: dict
    ) -> None:
        ruta = Path(entrada.get("ruta", ""))
        existe = bool(entrada.get("ruta")) and ruta.exists()
        nombre = entrada.get("titulo") or ruta.name or entrada.get("url", "")
        formato = str(entrada.get("formato", "")).upper()
        fecha = str(entrada.get("fecha", ""))
        hora = fecha[11:16] if len(fecha) >= 16 else "--:--"

        partes_sub = [p for p in (formato, ruta.name or entrada.get("url", "")) if p]
        if not existe:
            partes_sub.append("archivo no encontrado")
        subtitulo = " · ".join(partes_sub)

        fila = tk.Frame(padre, bg=CAMPO, padx=16, pady=8)
        fila.grid(row=fila_grid, column=0, sticky="ew")
        fila.columnconfigure(1, weight=1)

        lbl_hora = tk.Label(
            fila,
            text=hora,
            bg=CAMPO,
            fg=TENUE,
            font=("Segoe UI", 9),
            width=6,
            anchor="w",
        )
        lbl_hora.grid(row=0, column=0, rowspan=2, sticky="nw", pady=(1, 0))

        lbl_titulo = tk.Label(
            fila,
            text=nombre,
            bg=CAMPO,
            fg=TEXTO if existe else TENUE,
            font=("Segoe UI", 10),
            anchor="w",
            cursor="hand2" if existe else "",
        )
        lbl_titulo.grid(row=0, column=1, sticky="ew", padx=(4, 12))

        lbl_sub = tk.Label(
            fila,
            text=subtitulo,
            bg=CAMPO,
            fg="#6f7890" if existe else "#b86b6b",
            font=("Segoe UI", 8),
            anchor="w",
            cursor="hand2" if existe else "",
        )
        lbl_sub.grid(row=1, column=1, sticky="ew", padx=(4, 12))

        acciones = tk.Frame(fila, bg=CAMPO)
        acciones.grid(row=0, column=2, rowspan=2, sticky="e")

        btn_play = tk.Button(
            acciones,
            text="▶",
            command=lambda idx=indice: self._al_abrir(idx, abrir_archivo, self),
            bg=CAMPO,
            fg=TEXTO if existe else "#5a6176",
            activebackground=MORADO,
            activeforeground="#ffffff",
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            font=("Segoe UI", 9),
            padx=8,
            pady=4,
        )
        btn_play.grid(row=0, column=0, padx=(0, 2))

        btn_carpeta = tk.Button(
            acciones,
            text="Carpeta",
            command=lambda idx=indice: self._al_abrir(idx, mostrar_en_carpeta, self),
            bg=CAMPO,
            fg=TENUE if existe else "#5a6176",
            activebackground="#2f374a",
            activeforeground=TEXTO,
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            font=("Segoe UI", 8),
            padx=8,
            pady=4,
        )
        btn_carpeta.grid(row=0, column=1, padx=(0, 2))

        btn_quitar = tk.Button(
            acciones,
            text="✕",
            command=lambda idx=indice: self._al_quitar(idx),
            bg=CAMPO,
            fg=TENUE,
            activebackground="#3a232a",
            activeforeground=ROJO_TEXTO,
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            font=("Segoe UI", 9),
            padx=8,
            pady=4,
        )
        btn_quitar.grid(row=0, column=2)

        color_hover = "#272e3f"
        widgets_hover = (fila, lbl_hora, lbl_titulo, lbl_sub, acciones, btn_play, btn_carpeta, btn_quitar)

        def entrar(_e) -> None:
            for w in widgets_hover:
                w.configure(bg=color_hover)

        def salir(_e) -> None:
            for w in widgets_hover:
                w.configure(bg=CAMPO)

        def menu_contextual(evento, idx=indice, url=entrada.get("url", "")) -> None:
            menu = tk.Menu(
                self,
                tearoff=0,
                bg=CAMPO,
                fg=TEXTO,
                activebackground=MORADO,
                activeforeground="#ffffff",
                borderwidth=1,
                relief="solid",
                font=("Segoe UI", 9),
            )
            menu.add_command(
                label="Reproducir",
                command=lambda: self._al_abrir(idx, abrir_archivo, self),
            )
            menu.add_command(
                label="Ir al archivo",
                command=lambda: self._al_abrir(idx, mostrar_en_carpeta, self),
            )
            if url:
                menu.add_command(
                    label="Copiar URL",
                    command=lambda: self._al_copiar_url(url),
                )
            menu.add_separator()
            menu.add_command(
                label="Quitar del historial",
                command=lambda: self._al_quitar(idx),
            )
            self._menu_fila = menu
            try:
                menu.tk_popup(evento.x_root, evento.y_root)
            finally:
                menu.grab_release()

        for w in (fila, lbl_hora, lbl_titulo, lbl_sub):
            w.bind("<Enter>", entrar)
            w.bind("<Leave>", salir)
            w.bind(
                "<Double-1>",
                lambda _e, idx=indice: self._al_abrir(idx, abrir_archivo, self),
            )
            w.bind("<Button-3>", menu_contextual)

    def _cerrar(self) -> None:
        self._al_cerrar()
        self.destroy()


class Aplicacion(ttk.Frame):
    """Ventana principal con formulario, cola y menú de historial estilo Chromium."""

    def __init__(self, raiz: tk.Tk) -> None:
        super().__init__(raiz, padding=(18, 12))
        raiz.title(f"{config.APP_NAME} {config.APP_VERSION}")
        raiz.minsize(720, 560)
        self.raiz = raiz
        self.cola: queue.Queue[tuple[str, object]] = queue.Queue()
        self.hilo: threading.Thread | None = None
        self.ultima_descarga: Path | None = None
        self.cancelacion = threading.Event()
        self._evento_subs = threading.Event()
        self._respuesta_subs = False
        self._sondeo_activo = True
        self._after_info: str | None = None
        self._after_actualizaciones: str | None = None
        self._peticion_info = 0
        self._comprobando_actualizacion = False
        self._estado_previo_actualizacion = ""

        # Cola en memoria: cada elemento es {id, parametros, estado}.
        self.items_cola: list[dict] = []
        self._item_actual: dict | None = None

        aplicar_estilo(raiz)
        try:
            raiz.iconbitmap(str(config.ruta_recurso("assets", "icon.ico")))
        except tk.TclError:
            pass  # sin icono no se impide arrancar
        try:
            self._check_off = tk.PhotoImage(
                file=str(config.ruta_recurso("assets", "check_off.png"))
            )
            self._check_on = tk.PhotoImage(
                file=str(config.ruta_recurso("assets", "check_on.png"))
            )
        except tk.TclError:
            self._check_off = self._check_on = None

        ajustes = config.cargar_configuracion()
        self.url = tk.StringVar()
        self.formato = tk.StringVar(value=ajustes["mode"])
        self.calidad = tk.StringVar(value=ajustes["video_quality"])
        self.formato_audio = tk.StringVar(value=ajustes["audio_format"])
        self.bitrate_audio = tk.StringVar(value=ajustes["audio_bitrate"])
        self.subtitulos = tk.BooleanVar(value=ajustes["subtitulos"])
        self.subtitulos_formato = tk.StringVar(value=ajustes["subtitulos_formato"])
        self.transcribir_sin_subtitulos = tk.BooleanVar(
            value=ajustes["transcribir_sin_subtitulos"]
        )
        self.modelo_transcripcion = tk.StringVar(value=ajustes["modelo_transcripcion"])
        self.incrustar_subtitulos = tk.BooleanVar(value=ajustes["incrustar_subtitulos"])
        self.portada = tk.BooleanVar(value=ajustes["portada"])
        self.guardar_miniatura = tk.BooleanVar(value=ajustes["guardar_miniatura"])
        self.metadatos = tk.BooleanVar(value=ajustes["metadatos"])
        self.playlist = tk.BooleanVar(value=ajustes["playlist"])
        self.recortar = tk.BooleanVar(value=ajustes["recortar"])
        self.recorte_inicio = tk.StringVar(value=ajustes["recorte_inicio"])
        self.recorte_fin = tk.StringVar(value=ajustes["recorte_fin"])
        self.cookies = tk.StringVar(value=ajustes["cookies"])
        self.buscar_actualizaciones = tk.BooleanVar(
            value=bool(ajustes.get("buscar_actualizaciones", True))
        )
        self.carpeta = tk.StringVar(value=ajustes["download_dir"])
        self.info_video = tk.StringVar(value="")
        self.estado = tk.StringVar(value="Listo.")
        self._avanzado_visible = False
        self._cola_visible = False
        self._info_actual: dict = {}
        self._info_url: str = ""
        self._parametros_actuales: dict = {}
        self._anim_boton: str | None = None
        self._color_boton = MORADO
        self.historial = historial.cargar_historial()
        self._ventana_historial: VentanaHistorial | None = None
        self._menu_app: tk.Menu | None = None

        self._construir()
        for casilla, variable in (
            (self.casilla_subtitulos, self.subtitulos),
            (self.casilla_transcribir, self.transcribir_sin_subtitulos),
            (self.casilla_incrustar, self.incrustar_subtitulos),
            (self.casilla_portada, self.portada),
            (self.casilla_guardar_miniatura, self.guardar_miniatura),
            (self.casilla_metadatos, self.metadatos),
            (self.casilla_playlist, self.playlist),
            (self.casilla_recortar, self.recortar),
        ):
            self._actualizar_icono_casilla(casilla, variable)
        self._actualizar_calidad()
        self._preparar_interaccion()
        self.url.trace_add("write", self._al_cambiar_url)
        raiz.bind("<Control-h>", self._atajo_historial)
        raiz.bind("<Control-H>", self._atajo_historial)
        raiz.protocol("WM_DELETE_WINDOW", self._cerrar)
        self._programar_sondeo()
        self._programar_actualizaciones()

    # ------------------------------------------------------------------
    # Construcción de la interfaz
    # ------------------------------------------------------------------
    def _construir(self) -> None:
        self.configure(padding=0)
        self.grid(sticky="nsew")
        self.raiz.columnconfigure(0, weight=1)
        self.raiz.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        # Contenedor desplazable: evita que se recorten botones en pantallas bajas
        # (por ejemplo al maximizar en 1280×720 / 1366×768 o desplegar secciones).
        self._lienzo = tk.Canvas(
            self, bg=FONDO, highlightthickness=0, borderwidth=0
        )
        self._lienzo.grid(row=0, column=0, sticky="nsew")
        self._scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self._lienzo.yview
        )
        self._lienzo.configure(yscrollcommand=self._scrollbar.set)

        self._contenido = ttk.Frame(self._lienzo, padding=(18, 12))
        self._id_contenido = self._lienzo.create_window(
            (0, 0), window=self._contenido, anchor="nw"
        )
        self._contenido.columnconfigure(1, weight=1)
        self._contenido.bind("<Configure>", lambda _e: self._actualizar_scroll())
        self._lienzo.bind(
            "<Configure>",
            lambda e: (
                self._lienzo.itemconfigure(self._id_contenido, width=e.width),
                self._actualizar_scroll(),
            ),
        )
        self.raiz.bind("<MouseWheel>", self._al_rueda_principal)

        c = self._contenido

        # Fila 0: barra superior con botón de menú estilo Chromium (⋮)
        barra_superior = ttk.Frame(c)
        barra_superior.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        barra_superior.columnconfigure(0, weight=1)
        self.boton_menu = tk.Button(
            barra_superior,
            text="⋮",
            command=self._mostrar_menu_app,
            bg=FONDO,
            fg=TENUE,
            activebackground=CAMPO,
            activeforeground=TEXTO,
            relief="flat",
            borderwidth=0,
            cursor="hand2",
            font=("Segoe UI", 13, "bold"),
            padx=8,
            pady=0,
            takefocus=0,
        )
        self.boton_menu.grid(row=0, column=1, sticky="e")
        self.boton_menu.bind("<Enter>", lambda _e: self.boton_menu.configure(bg=CAMPO, fg=TEXTO))
        self.boton_menu.bind("<Leave>", lambda _e: self.boton_menu.configure(bg=FONDO, fg=TENUE))

        # Fila 1: URL + Pegar
        ttk.Label(c, text="URL del video:").grid(
            row=1, column=0, sticky="w", padx=(0, 12), pady=(6, 2)
        )
        self.entrada_url = ttk.Entry(c, textvariable=self.url)
        self.entrada_url.grid(row=1, column=1, sticky="ew", pady=(6, 2))
        self.entrada_url.bind("<Return>", lambda _evento: self.iniciar_descarga())
        self.boton_pegar = ttk.Button(
            c, text="Pegar", command=self.pegar_url, style="Secundario.TButton"
        )
        self.boton_pegar.grid(row=1, column=2, padx=(8, 0), pady=(6, 2))

        # Fila 2: vista previa (título · canal · duración)
        self.etiqueta_info = ttk.Label(
            c, textvariable=self.info_video, style="Info.TLabel"
        )
        self.etiqueta_info.grid(row=2, column=1, columnspan=2, sticky="w", pady=(0, 4))

        # Fila 3: formato
        ttk.Label(c, text="Formato:").grid(
            row=3, column=0, sticky="w", padx=(0, 12), pady=6
        )
        marco_formato = ttk.Frame(c)
        marco_formato.grid(row=3, column=1, columnspan=2, sticky="w", pady=6)
        self.radio_video = ttk.Radiobutton(
            marco_formato,
            text="Video (MP4)",
            value="video",
            variable=self.formato,
            style="Pildora.TRadiobutton",
            command=self._actualizar_calidad,
        )
        self.radio_video.grid(row=0, column=0, padx=(0, 8))
        self.radio_audio = ttk.Radiobutton(
            marco_formato,
            text="Audio",
            value="audio",
            variable=self.formato,
            style="Pildora.TRadiobutton",
            command=self._actualizar_calidad,
        )
        self.radio_audio.grid(row=0, column=1, padx=(0, 8))
        self.radio_subtitulos = ttk.Radiobutton(
            marco_formato,
            text="Solo subtítulos",
            value="subtitulos",
            variable=self.formato,
            style="Pildora.TRadiobutton",
            command=self._actualizar_calidad,
        )
        self.radio_subtitulos.grid(row=0, column=2)

        # Fila 4: calidad de video
        ttk.Label(c, text="Calidad máxima:").grid(
            row=4, column=0, sticky="w", padx=(0, 12), pady=6
        )
        self.combo_calidad = ttk.Combobox(
            c,
            textvariable=self.calidad,
            values=(*config.CALIDADES, "best"),
            state="readonly",
            width=8,
        )
        self.combo_calidad.grid(row=4, column=1, sticky="w", pady=6)

        # Fila 5: formato y bitrate de audio
        ttk.Label(c, text="Audio:").grid(
            row=5, column=0, sticky="w", padx=(0, 12), pady=6
        )
        marco_audio = ttk.Frame(c)
        marco_audio.grid(row=5, column=1, columnspan=2, sticky="w", pady=6)
        self.combo_audio_formato = ttk.Combobox(
            marco_audio,
            textvariable=self.formato_audio,
            values=config.AUDIO_FORMATOS,
            state="readonly",
            width=6,
        )
        self.combo_audio_formato.grid(row=0, column=0)
        self.combo_audio_bitrate = ttk.Combobox(
            marco_audio,
            textvariable=self.bitrate_audio,
            values=config.AUDIO_BITRATES,
            state="readonly",
            width=5,
        )
        self.combo_audio_bitrate.grid(row=0, column=1, padx=(8, 4))
        ttk.Label(marco_audio, text="kbps").grid(row=0, column=2)

        # Fila 6: subtítulos + formato
        marco_subs = ttk.Frame(c)
        marco_subs.grid(row=6, column=1, columnspan=2, sticky="w", pady=6)
        self.casilla_subtitulos = ttk.Checkbutton(
            marco_subs,
            text="Incluir subtítulos (es, en)",
            variable=self.subtitulos,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: (
                self._actualizar_icono_casilla(self.casilla_subtitulos, self.subtitulos),
                self._actualizar_calidad(),
            ),
        )
        self.casilla_subtitulos.grid(row=0, column=0)
        self.combo_subtitulos_formato = ttk.Combobox(
            marco_subs,
            textvariable=self.subtitulos_formato,
            values=config.SUBTITULOS_FORMATOS,
            state="readonly",
            width=5,
        )
        self.combo_subtitulos_formato.grid(row=0, column=1, padx=(10, 0))

        # Fila 7: botón desplegable de opciones avanzadas
        self.boton_avanzado = ttk.Button(
            c,
            text="Opciones avanzadas ▾",
            command=self._alternar_avanzado,
            style="Enlace.TButton",
        )
        self.boton_avanzado.grid(
            row=7, column=1, columnspan=2, sticky="w", pady=(2, 2)
        )

        # Fila 8: marco de opciones avanzadas (oculto al inicio)
        self.marco_avanzado = ttk.Frame(c)
        self.marco_avanzado.columnconfigure(0, weight=1)
        self.casilla_incrustar = ttk.Checkbutton(
            self.marco_avanzado,
            text="Incrustar subtítulos en el video",
            variable=self.incrustar_subtitulos,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: self._actualizar_icono_casilla(
                self.casilla_incrustar, self.incrustar_subtitulos
            ),
        )
        self.casilla_incrustar.grid(row=0, column=0, columnspan=2, sticky="w", pady=4)
        self.casilla_portada = ttk.Checkbutton(
            self.marco_avanzado,
            text="Incrustar portada (miniatura)",
            variable=self.portada,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: self._actualizar_icono_casilla(
                self.casilla_portada, self.portada
            ),
        )
        self.casilla_portada.grid(row=1, column=0, columnspan=2, sticky="w", pady=4)
        self.casilla_guardar_miniatura = ttk.Checkbutton(
            self.marco_avanzado,
            text="Guardar miniatura como imagen (PNG)",
            variable=self.guardar_miniatura,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: self._actualizar_icono_casilla(
                self.casilla_guardar_miniatura, self.guardar_miniatura
            ),
        )
        self.casilla_guardar_miniatura.grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        self.casilla_metadatos = ttk.Checkbutton(
            self.marco_avanzado,
            text="Añadir metadatos (título, artista…)",
            variable=self.metadatos,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: self._actualizar_icono_casilla(
                self.casilla_metadatos, self.metadatos
            ),
        )
        self.casilla_metadatos.grid(row=3, column=0, columnspan=2, sticky="w", pady=4)
        self.casilla_playlist = ttk.Checkbutton(
            self.marco_avanzado,
            text="Descargar la lista de reproducción completa",
            variable=self.playlist,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: self._actualizar_icono_casilla(
                self.casilla_playlist, self.playlist
            ),
        )
        self.casilla_playlist.grid(row=4, column=0, columnspan=2, sticky="w", pady=4)

        marco_recorte = ttk.Frame(self.marco_avanzado)
        marco_recorte.grid(row=5, column=0, sticky="ew", pady=4)
        marco_recorte.columnconfigure(1, weight=1)
        self.casilla_recortar = ttk.Checkbutton(
            marco_recorte,
            text="Recortar el video (elige el tramo con la línea de abajo)",
            variable=self.recortar,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=self._al_cambiar_recorte,
        )
        self.casilla_recortar.grid(row=0, column=0, columnspan=2, sticky="w")
        marco_horas = ttk.Frame(marco_recorte)
        marco_horas.grid(row=1, column=0, sticky="w", pady=(2, 0))
        ttk.Label(marco_horas, text="Inicio:").grid(row=0, column=0)
        self.entrada_recorte_inicio = ttk.Entry(
            marco_horas, textvariable=self.recorte_inicio, width=9
        )
        self.entrada_recorte_inicio.grid(row=0, column=1, padx=(6, 12))
        ttk.Label(marco_horas, text="Fin:").grid(row=0, column=2)
        self.entrada_recorte_fin = ttk.Entry(
            marco_horas, textvariable=self.recorte_fin, width=9
        )
        self.entrada_recorte_fin.grid(row=0, column=3, padx=(6, 8))
        ttk.Label(marco_horas, text="mm:ss o hh:mm:ss").grid(row=0, column=4)
        self.linea_tiempo = LineaTiempo(marco_recorte, self.recorte_inicio, self.recorte_fin)
        self.linea_tiempo.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        marco_transcribir = ttk.Frame(self.marco_avanzado)
        marco_transcribir.grid(row=6, column=0, sticky="ew", pady=4)
        self.casilla_transcribir = ttk.Checkbutton(
            marco_transcribir,
            text="Transcribir el audio con Whisper si no hay subtítulos",
            variable=self.transcribir_sin_subtitulos,
            image=self._check_off,
            compound="left",
            style="Casilla.TCheckbutton",
            command=lambda: (
                self._actualizar_icono_casilla(
                    self.casilla_transcribir, self.transcribir_sin_subtitulos
                ),
                self._actualizar_calidad(),
            ),
        )
        self.casilla_transcribir.grid(row=0, column=0, sticky="w")
        self.combo_modelo_transcripcion = ttk.Combobox(
            marco_transcribir,
            textvariable=self.modelo_transcripcion,
            values=config.MODELOS_TRANSCRIPCION,
            state="readonly",
            width=8,
        )
        self.combo_modelo_transcripcion.grid(row=0, column=1, padx=(8, 0))
        ttk.Label(marco_transcribir, text="modelo").grid(row=0, column=2, padx=(6, 0))
        ttk.Label(
            marco_transcribir,
            text=(
                "Se usa cuando la plataforma no trae subtítulos (TikTok, Instagram, X…). "
                "El modelo se descarga la primera vez y la transcripción corre en tu PC."
            ),
            style="Info.TLabel",
            wraplength=540,
            justify="left",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))

        marco_cookies = ttk.Frame(self.marco_avanzado)
        marco_cookies.grid(row=7, column=0, sticky="ew", pady=4)
        ttk.Label(marco_cookies, text="Cookies del navegador:").grid(
            row=0, column=0, sticky="w"
        )
        self.combo_cookies = ttk.Combobox(
            marco_cookies,
            textvariable=self.cookies,
            values=("ninguno", *config.NAVEGADORES_COOKIES),
            state="readonly",
            width=9,
        )
        self.combo_cookies.grid(row=0, column=1, padx=(8, 0))
        ttk.Label(
            marco_cookies,
            text=(
                "Solo hace falta para videos privados, de miembros o con restricción de "
                "edad: usa la sesión ya iniciada en Chrome, Edge o Firefox. "
                "Déjalo en «ninguno» para videos públicos; si falla, cierra ese navegador."
            ),
            style="Info.TLabel",
            wraplength=540,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # Fila 9: carpeta de destino
        ttk.Label(c, text="Carpeta de destino:").grid(
            row=9, column=0, sticky="w", padx=(0, 12), pady=6
        )
        self.entrada_carpeta = ttk.Entry(c, textvariable=self.carpeta)
        self.entrada_carpeta.grid(row=9, column=1, sticky="ew", pady=6)
        self.boton_carpeta = ttk.Button(
            c,
            text="Elegir…",
            command=self.elegir_carpeta,
            style="Secundario.TButton",
        )
        self.boton_carpeta.grid(row=9, column=2, padx=(8, 0), pady=6)

        # Fila 10: Descargar + Cancelar + Añadir a la cola
        marco_descarga = ttk.Frame(c)
        marco_descarga.grid(row=10, column=1, columnspan=2, sticky="ew", pady=(8, 8))
        marco_descarga.columnconfigure(0, weight=1)
        self.boton_descargar = ttk.Button(
            marco_descarga,
            text="Descargar",
            command=self.iniciar_descarga,
            style="Descargar.TButton",
        )
        self.boton_descargar.grid(row=0, column=0, sticky="ew")
        self.boton_cancelar = ttk.Button(
            marco_descarga,
            text="Cancelar",
            command=self.cancelar_descarga,
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_cancelar.grid(row=0, column=1, padx=(8, 0))
        self.boton_a_cola = ttk.Button(
            marco_descarga,
            text="Añadir a la cola",
            command=self.agregar_a_cola,
            style="Secundario.TButton",
        )
        self.boton_a_cola.grid(row=0, column=2, padx=(8, 0))
        self.boton_limpiar = ttk.Button(
            marco_descarga,
            text="Limpiar",
            command=self.limpiar,
            style="Secundario.TButton",
        )
        self.boton_limpiar.grid(row=0, column=3, padx=(8, 0))

        # Fila 11: acciones sobre la última descarga
        marco_acciones = ttk.Frame(c)
        marco_acciones.grid(row=11, column=1, columnspan=2, sticky="ew", pady=(0, 6))
        marco_acciones.columnconfigure((0, 1), weight=1)
        self.boton_reproducir = ttk.Button(
            marco_acciones,
            text="▶  Reproducir",
            command=lambda: self._abrir_descarga(abrir_archivo),
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_reproducir.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.boton_ir = ttk.Button(
            marco_acciones,
            text="Ir a la carpeta del video",
            command=lambda: self._abrir_descarga(mostrar_en_carpeta),
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_ir.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        # Fila 12: barra de progreso
        self.barra = ttk.Progressbar(
            c,
            mode="determinate",
            maximum=100,
            style="Verde.Horizontal.TProgressbar",
        )
        self.barra.grid(row=12, column=0, columnspan=3, sticky="ew", pady=6)

        # Fila 13: estado
        self.etiqueta_estado = ttk.Label(
            c, textvariable=self.estado, style="Estado.TLabel"
        )
        self.etiqueta_estado.grid(row=13, column=0, columnspan=3, sticky="w", pady=(4, 0))

        # Fila 14-15: cola de descargas contraíble (el historial vive en el menú ⋮)
        self._construir_cola()

        # Fila 16: pie
        ttk.Label(
            c,
            text="Simón Diaz",
            style="Pie.TLabel",
        ).grid(row=16, column=0, columnspan=3, sticky="e", pady=(6, 0))

    def _construir_cola(self) -> None:
        c = self._contenido
        self.boton_cola = ttk.Button(
            c,
            text="Cola (0) ▾",
            command=self._alternar_cola,
            style="Enlace.TButton",
        )
        self.boton_cola.grid(row=14, column=0, columnspan=3, sticky="w", pady=(8, 2))

        # Marco oculto al inicio; se muestra/oculta igual que Opciones avanzadas.
        self.marco_cola = ttk.Frame(c)
        self.marco_cola.columnconfigure(0, weight=1)
        self.tabla_cola = ttk.Treeview(
            self.marco_cola,
            columns=("url", "estado"),
            show="headings",
            height=3,
            selectmode="browse",
        )
        self.tabla_cola.heading("url", text="URL")
        self.tabla_cola.heading("estado", text="Estado")
        self.tabla_cola.column("url", width=520, anchor="w")
        self.tabla_cola.column("estado", width=120, anchor="center")
        self.tabla_cola.grid(row=0, column=0, sticky="ew")

        marco_botones = ttk.Frame(self.marco_cola)
        marco_botones.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        marco_botones.columnconfigure(2, weight=1)
        self.boton_cola_quitar = ttk.Button(
            marco_botones,
            text="Quitar seleccionada",
            command=self._quitar_de_cola,
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_cola_quitar.grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.boton_cola_reintentar = ttk.Button(
            marco_botones,
            text="Reintentar",
            command=self._reintentar_cola,
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_cola_reintentar.grid(row=0, column=1, sticky="w")
        self.boton_cola_vaciar = ttk.Button(
            marco_botones,
            text="Vaciar cola",
            command=self._vaciar_cola,
            style="Secundario.TButton",
            state="disabled",
        )
        self.boton_cola_vaciar.grid(row=0, column=2, sticky="e")
        self.tabla_cola.bind("<<TreeviewSelect>>", self._al_seleccionar_cola)
        ttk.Label(
            self.marco_cola,
            text="Los elementos se descargan en orden, uno detrás de otro. Añade varios con «Añadir a la cola».",
            style="Info.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(6, 0))

    # ------------------------------------------------------------------
    # Desplazamiento, secciones desplegables y estado de controles
    # ------------------------------------------------------------------
    def _actualizar_scroll(self) -> None:
        bbox = self._lienzo.bbox("all")
        if not bbox:
            return
        self._lienzo.configure(scrollregion=bbox)
        contenido_alto = bbox[3] - bbox[1]
        visible_alto = self._lienzo.winfo_height()
        if visible_alto > 1 and contenido_alto > visible_alto:
            self._scrollbar.grid(row=0, column=1, sticky="ns")
        else:
            self._scrollbar.grid_remove()
            self._lienzo.yview_moveto(0)

    def _al_rueda_principal(self, evento) -> None:
        if self._ventana_historial is not None and self._ventana_historial.winfo_exists():
            if evento.widget.winfo_toplevel() == self._ventana_historial:
                return
        if evento.widget.winfo_toplevel() != self.raiz:
            return
        if not self._scrollbar.winfo_ismapped():
            return
        self._lienzo.yview_scroll(int(-1 * (evento.delta / 120)), "units")

    def _alternar_avanzado(self) -> None:
        self._avanzado_visible = not self._avanzado_visible
        if self._avanzado_visible:
            self.marco_avanzado.grid(
                row=8, column=0, columnspan=3, sticky="ew", padx=(0, 0), pady=(2, 4)
            )
            self.boton_avanzado.configure(text="Opciones avanzadas ▴")
        else:
            self.marco_avanzado.grid_remove()
            self.boton_avanzado.configure(text="Opciones avanzadas ▾")
        self.raiz.after_idle(self._actualizar_scroll)

    def _alternar_cola(self) -> None:
        self._cola_visible = not self._cola_visible
        if self._cola_visible:
            self.marco_cola.grid(
                row=15, column=0, columnspan=3, sticky="ew", pady=(2, 4)
            )
            self.raiz.after_idle(self._mostrar_cola_en_vista)
        else:
            self.marco_cola.grid_remove()
            self.raiz.after_idle(self._actualizar_scroll)
        self._actualizar_titulo_cola()

    def _mostrar_cola_en_vista(self) -> None:
        self._actualizar_scroll()
        if self._scrollbar.winfo_ismapped():
            self._lienzo.yview_moveto(1.0)

    def _actualizar_titulo_cola(self) -> None:
        flecha = "▴" if self._cola_visible else "▾"
        self.boton_cola.configure(text=f"Cola ({len(self.items_cola)}) {flecha}")

    def _actualizar_icono_casilla(self, casilla, variable) -> None:
        """Intercambia check_off/check_on según el estado de la casilla."""
        if self._check_on is not None and self._check_off is not None:
            casilla.configure(image=self._check_on if variable.get() else self._check_off)

    def _actualizar_calidad(self) -> None:
        """Habilita/deshabilita controles según el modo elegido."""
        modo = self.formato.get()
        hay_subtitulos = modo == "subtitulos" or bool(self.subtitulos.get())
        controles = (
            (self.combo_calidad, modo == "video", True),
            (self.combo_audio_formato, modo == "audio", True),
            (self.combo_audio_bitrate, modo == "audio", True),
            (self.combo_subtitulos_formato, hay_subtitulos, True),
            (self.casilla_subtitulos, True, False),
            (self.casilla_transcribir, hay_subtitulos, False),
            (
                self.combo_modelo_transcripcion,
                hay_subtitulos and self.transcribir_sin_subtitulos.get(),
                True,
            ),
            (self.casilla_incrustar, modo == "video" and hay_subtitulos, False),
            (self.casilla_portada, modo == "video", False),
            (self.casilla_guardar_miniatura, modo == "video", False),
            (self.casilla_metadatos, modo in ("video", "audio"), False),
            (self.casilla_playlist, True, False),
            (self.combo_cookies, True, True),
            (self.casilla_recortar, modo in ("video", "audio"), False),
            (self.entrada_recorte_inicio, modo in ("video", "audio") and self.recortar.get(), False),
            (self.entrada_recorte_fin, modo in ("video", "audio") and self.recortar.get(), False),
        )
        for widget, activo, solo_lectura in controles:
            estado = ["!disabled"] if activo else ["disabled"]
            if activo and solo_lectura:
                estado.append("readonly")
            widget.state(estado)
        self.linea_tiempo.configurar_habilitada(
            modo in ("video", "audio") and self.recortar.get()
        )

    def _al_cambiar_recorte(self) -> None:
        self._actualizar_icono_casilla(self.casilla_recortar, self.recortar)
        self._actualizar_calidad()

    def _preparar_interaccion(self) -> None:
        """Cursor de mano en todos los controles clicables + animación del botón principal."""
        def recorrer(widget) -> None:
            if widget.winfo_class() in ("TButton", "TCheckbutton", "TRadiobutton"):
                try:
                    widget.configure(cursor="hand2")
                except tk.TclError:
                    pass
            for hijo in widget.winfo_children():
                recorrer(hijo)

        recorrer(self)
        self.boton_descargar.bind("<Enter>", lambda _e: self._fundir_boton(MORADO_CLARO))
        self.boton_descargar.bind("<Leave>", lambda _e: self._fundir_boton(MORADO))

    def _fundir_boton(self, destino: str, pasos: int = 8) -> None:
        """Transición suave del color del botón Descargar al pasar el ratón."""
        if self._anim_boton is not None:
            try:
                self.raiz.after_cancel(self._anim_boton)
            except tk.TclError:
                pass
            self._anim_boton = None
        origen = self._color_boton
        estilo = ttk.Style(self.raiz)

        def paso(i: int) -> None:
            color = _mezclar_color(origen, destino, i / pasos)
            self._color_boton = color
            estilo.configure("Descargar.TButton", background=color)
            if i < pasos:
                self._anim_boton = self.raiz.after(18, lambda: paso(i + 1))
            else:
                self._anim_boton = None

        paso(1)

    def _abrir_descarga(self, accion) -> None:
        """Ejecuta 'Reproducir' o 'Ir al video' sobre la última descarga."""
        ruta = self.ultima_descarga
        if ruta is None or not ruta.exists():
            return
        try:
            accion(ruta)
        except Exception as exc:
            messagebox.showerror(
                "No se pudo abrir",
                f"No se pudo abrir el archivo:\n{exc}",
                parent=self.raiz,
            )

    def _actualizar_botones_acciones(self) -> None:
        hay_archivo = self.ultima_descarga is not None and self.ultima_descarga.exists()
        estado = ["!disabled"] if hay_archivo else ["disabled"]
        self.boton_reproducir.state(estado)
        self.boton_ir.state(estado)

    def _mostrar_estado(self, texto: str, tipo: str = "normal") -> None:
        estilos = {
            "normal": "Estado.TLabel",
            "ok": "EstadoOk.TLabel",
            "error": "EstadoError.TLabel",
        }
        self.etiqueta_estado.configure(style=estilos.get(tipo, "Estado.TLabel"))
        self.estado.set(texto)

    # ------------------------------------------------------------------
    # Menú estilo Chromium y ventana de historial
    # ------------------------------------------------------------------
    def _atajo_historial(self, _evento=None) -> str:
        self.abrir_historial()
        return "break"

    def _mostrar_menu_app(self) -> None:
        estilo_menu = {
            "tearoff": 0,
            "bg": CAMPO,
            "fg": TEXTO,
            "activebackground": MORADO,
            "activeforeground": "#ffffff",
            "disabledforeground": "#6b7388",
            "borderwidth": 1,
            "relief": "solid",
            "font": ("Segoe UI", 9),
        }
        menu = tk.Menu(self.raiz, **estilo_menu)
        submenu_hist = tk.Menu(menu, **estilo_menu)
        submenu_hist.add_command(
            label="Historial",
            accelerator="Ctrl+H",
            command=self.abrir_historial,
        )
        submenu_hist.add_separator()
        submenu_hist.add_command(label="Descargas recientes", state="disabled")
        recientes = self.historial[:8]
        if recientes:
            for indice, entrada in enumerate(recientes):
                etiqueta = _etiqueta_menu_historial(entrada)
                submenu_hist.add_command(
                    label=etiqueta,
                    command=lambda idx=indice: self._abrir_entrada_historial(
                        idx, abrir_archivo, self.raiz
                    ),
                )
        else:
            submenu_hist.add_command(label="(Sin descargas recientes)", state="disabled")

        menu.add_cascade(label="Historial", menu=submenu_hist)
        menu.add_separator()
        menu.add_command(
            label=f"Versión instalada: {config.APP_VERSION}",
            state="disabled",
        )
        menu.add_command(
            label="Buscar actualizaciones…",
            command=lambda: self.comprobar_actualizaciones(manual=True),
        )
        menu.add_checkbutton(
            label="Avisar de versiones nuevas al iniciar",
            variable=self.buscar_actualizaciones,
            command=self._guardar_ajustes,
        )
        menu.add_separator()
        if buscar_vlc() is not None:
            menu.add_command(
                label="Reproductor: VLC Media Player (recomendado)",
                state="disabled",
            )
        else:
            menu.add_command(
                label="Instalar VLC (reproductor recomendado)…",
                command=self._abrir_pagina_vlc,
            )
        menu.add_command(
            label="Abrir carpeta de descargas",
            command=self._abrir_carpeta_descargas,
        )
        self._menu_app = menu
        x = self.boton_menu.winfo_rootx() + self.boton_menu.winfo_width() - 180
        y = self.boton_menu.winfo_rooty() + self.boton_menu.winfo_height()
        try:
            menu.tk_popup(max(0, x), y)
        finally:
            menu.grab_release()

    def _programar_actualizaciones(self) -> None:
        """Comprueba si hay Release nueva en cada arranque (si está activado)."""
        if not self.buscar_actualizaciones.get():
            return
        self._after_actualizaciones = self.raiz.after(
            1500, self._comprobar_actualizaciones_al_iniciar
        )

    def _comprobar_actualizaciones_al_iniciar(self) -> None:
        self._after_actualizaciones = None
        if self.buscar_actualizaciones.get():
            self.comprobar_actualizaciones(manual=False)

    def comprobar_actualizaciones(self, manual: bool = True) -> None:
        """Lanza la comprobación en segundo plano; el hilo nunca toca widgets."""
        if self._comprobando_actualizacion:
            if manual:
                messagebox.showinfo(
                    "Actualizaciones",
                    "Ya se está comprobando si hay una versión nueva.",
                    parent=self.raiz,
                )
            return
        self._comprobando_actualizacion = True
        if manual:
            self._estado_previo_actualizacion = self.estado.get()
            self._mostrar_estado("Buscando actualizaciones…")
        threading.Thread(
            target=self._trabajar_actualizacion, args=(manual,), daemon=True
        ).start()

    def _trabajar_actualizacion(self, manual: bool) -> None:
        resultado = actualizaciones.comprobar(version_actual=config.APP_VERSION)
        self.cola.put((ACTUALIZACION, (manual, resultado)))

    def _aplicar_resultado_actualizacion(self, manual: bool, resultado) -> None:
        self._comprobando_actualizacion = False
        if manual and self.estado.get() == "Buscando actualizaciones…":
            self._mostrar_estado(self._estado_previo_actualizacion or "Listo.")
        if resultado.estado == "disponible" and resultado.actualizacion is not None:
            abrir = messagebox.askyesno(
                "Nueva versión disponible",
                actualizaciones.mensaje_actualizacion(resultado),
                parent=self.raiz,
            )
            if abrir:
                self._abrir_pagina_release(resultado.actualizacion.url_release)
        elif manual and resultado.estado == "actualizada":
            messagebox.showinfo(
                "Actualizaciones",
                f"Tienes la última versión ({resultado.version_actual}).",
                parent=self.raiz,
            )
        elif manual:
            messagebox.showwarning(
                "Actualizaciones",
                "No se pudo comprobar si hay una versión nueva.\n\n"
                f"{resultado.detalle}",
                parent=self.raiz,
            )

    def _abrir_pagina_release(self, url: str) -> None:
        if not isinstance(url, str) or not url.startswith("https://"):
            return
        try:
            webbrowser.open(url, new=2)
        except Exception as exc:
            messagebox.showerror(
                "No se pudo abrir",
                f"No se pudo abrir la página de la Release:\n{exc}",
                parent=self.raiz,
            )

    def _abrir_pagina_vlc(self) -> None:
        try:
            webbrowser.open(URL_VLC, new=2)
        except Exception:
            pass

    def _abrir_carpeta_descargas(self) -> None:
        carpeta = Path(self.carpeta.get().strip() or config.DOWNLOAD_DIR)
        if not carpeta.is_dir():
            messagebox.showwarning(
                "Carpeta no encontrada",
                f"La carpeta no existe:\n{carpeta}",
                parent=self.raiz,
            )
            return
        try:
            abrir_archivo(carpeta)
        except Exception as exc:
            messagebox.showerror(
                "No se pudo abrir",
                f"No se pudo abrir la carpeta:\n{exc}",
                parent=self.raiz,
            )

    def abrir_historial(self) -> None:
        """Abre (o trae al frente) la ventana de historial estilo Chromium."""
        if (
            self._ventana_historial is not None
            and self._ventana_historial.winfo_exists()
        ):
            self._ventana_historial.deiconify()
            self._ventana_historial.lift()
            self._ventana_historial.focus_force()
            self._ventana_historial.entrada_busqueda.focus_set()
            return
        self._ventana_historial = VentanaHistorial(
            self.raiz,
            self.historial,
            al_abrir=self._abrir_entrada_historial,
            al_quitar=self._quitar_entrada_historial,
            al_limpiar=self._limpiar_historial,
            al_copiar_url=self._copiar_url_historial,
            al_cerrar=self._al_cerrar_ventana_historial,
        )

    def _al_cerrar_ventana_historial(self) -> None:
        self._ventana_historial = None

    def _refrescar_historial_abierto(self) -> None:
        if (
            self._ventana_historial is not None
            and self._ventana_historial.winfo_exists()
        ):
            self._ventana_historial.refrescar(self.historial)

    def _abrir_entrada_historial(self, indice: int, accion, padre) -> None:
        if not (0 <= indice < len(self.historial)):
            return
        entrada = self.historial[indice]
        ruta = Path(entrada.get("ruta", ""))
        if not ruta.exists():
            messagebox.showwarning(
                "Archivo no encontrado",
                f"El archivo ya no existe:\n{ruta}",
                parent=padre,
            )
            return
        try:
            accion(ruta)
        except Exception as exc:
            messagebox.showerror(
                "No se pudo abrir",
                f"No se pudo abrir el archivo:\n{exc}",
                parent=padre,
            )

    def _quitar_entrada_historial(self, indice: int) -> None:
        self.historial = historial.quitar_entrada(indice)
        self._refrescar_historial_abierto()

    def _limpiar_historial(self) -> None:
        self.historial = historial.limpiar_historial()
        self._refrescar_historial_abierto()

    def _copiar_url_historial(self, url: str) -> None:
        try:
            self.raiz.clipboard_clear()
            self.raiz.clipboard_append(url)
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # Cola (vista)
    # ------------------------------------------------------------------
    def _refrescar_cola(self) -> None:
        self.tabla_cola.delete(*self.tabla_cola.get_children())
        for item in self.items_cola:
            self.tabla_cola.insert(
                "", "end", iid=item["id"], values=(item["parametros"]["url"], item["estado"])
            )
        self.boton_cola_vaciar.state(["!disabled"] if len(self.items_cola) > 1 or (self.items_cola and self._item_actual is None) else ["disabled"])
        self._actualizar_titulo_cola()
        self._al_seleccionar_cola()

    def _al_seleccionar_cola(self, _evento=None) -> None:
        seleccion = self.tabla_cola.selection()
        item = next((i for i in self.items_cola if i["id"] == seleccion[0]), None) if seleccion else None
        es_actual = item is not None and self._item_actual is not None and item["id"] == self._item_actual["id"]
        quitar = item is not None and not es_actual
        self.boton_cola_quitar.state(["!disabled"] if quitar else ["disabled"])
        reintentar = quitar and item["estado"] in ("error", "cancelada")
        self.boton_cola_reintentar.state(["!disabled"] if reintentar else ["disabled"])

    def _quitar_de_cola(self) -> None:
        seleccion = self.tabla_cola.selection()
        if not seleccion:
            return
        item = next((i for i in self.items_cola if i["id"] == seleccion[0]), None)
        if item is None or (self._item_actual and item["id"] == self._item_actual["id"]):
            return
        self.items_cola.remove(item)
        self._refrescar_cola()
        self._actualizar_boton_cola()

    def _reintentar_cola(self) -> None:
        seleccion = self.tabla_cola.selection()
        if not seleccion:
            return
        item = next((i for i in self.items_cola if i["id"] == seleccion[0]), None)
        if item is None or item["estado"] not in ("error", "cancelada"):
            return
        item["estado"] = "pendiente"
        self._refrescar_cola()
        self._actualizar_boton_cola()
        self._siguiente_en_cola()

    def _vaciar_cola(self) -> None:
        self.items_cola = [
            i
            for i in self.items_cola
            if self._item_actual is not None and i["id"] == self._item_actual["id"]
        ]
        self._refrescar_cola()
        self._actualizar_boton_cola()

    def _actualizar_boton_cola(self) -> None:
        hay = bool(self.items_cola)
        self.boton_cola_vaciar.state(["!disabled"] if hay else ["disabled"])
        self._al_seleccionar_cola()

    # ------------------------------------------------------------------
    # Acciones del usuario
    # ------------------------------------------------------------------
    def pegar_url(self) -> None:
        """Copia el portapapeles al campo URL si contiene texto."""
        try:
            texto = self.raiz.clipboard_get().strip()
        except tk.TclError:
            return
        if texto:
            self.url.set(texto)
            self.entrada_url.icursor("end")

    def _al_cambiar_url(self, *_args) -> None:
        """Debounce de la vista previa al escribir o pegar una URL."""
        if self._after_info is not None:
            try:
                self.raiz.after_cancel(self._after_info)
            except tk.TclError:
                pass
            self._after_info = None
        self._peticion_info += 1
        self.info_video.set("")
        self.linea_tiempo.limpiar()
        url = self.url.get().strip()
        if not url_valida(url):
            return
        peticion = self._peticion_info
        self._after_info = self.raiz.after(600, lambda: self._lanzar_info(url, peticion))

    def _lanzar_info(self, url: str, peticion: int) -> None:
        self._after_info = None
        self.info_video.set("Consultando video…")
        threading.Thread(
            target=self._trabajar_info, args=(url, peticion), daemon=True
        ).start()

    def _trabajar_info(self, url: str, peticion: int) -> None:
        try:
            datos = obtener_info(url)
        except Exception as exc:
            self.cola.put((INFO_ERROR, (peticion, str(exc))))
        else:
            self.cola.put((INFO, (peticion, datos)))

    def _aplicar_info(self, peticion: int, datos: dict) -> None:
        if peticion != self._peticion_info:
            return  # respuesta de una URL anterior
        self._info_actual = datos
        self._info_url = self.url.get().strip()
        partes = [datos.get("titulo") or ""]
        if datos.get("canal"):
            partes.append(datos["canal"])
        if datos.get("duracion"):
            partes.append(_duracion_larga(datos["duracion"]))
        linea = " · ".join(p for p in partes if p)
        resumen = resumen_subtitulos(
            datos,
            transcribir=bool(
                self.transcribir_sin_subtitulos.get()
                and (self.subtitulos.get() or self.formato.get() == "subtitulos")
            ),
        )
        self.info_video.set(f"{linea}\n{resumen}" if linea else resumen)
        self.linea_tiempo.establecer_duracion(datos.get("duracion"))

    def limpiar(self) -> None:
        """Restablece la ventana al estado inicial de cuando recién se abre la app."""
        if self._ocupado():
            return
        if self._after_info is not None:
            try:
                self.raiz.after_cancel(self._after_info)
            except tk.TclError:
                pass
            self._after_info = None
        self._peticion_info += 1

        ajustes = config.cargar_configuracion()
        self.url.set("")
        # El trace de self.url incrementa _peticion_info y limpia vista previa/línea de tiempo.
        self.formato.set(ajustes["mode"])
        self.calidad.set(ajustes["video_quality"])
        self.formato_audio.set(ajustes["audio_format"])
        self.bitrate_audio.set(ajustes["audio_bitrate"])
        self.subtitulos.set(ajustes["subtitulos"])
        self.subtitulos_formato.set(ajustes["subtitulos_formato"])
        self.transcribir_sin_subtitulos.set(ajustes["transcribir_sin_subtitulos"])
        self.modelo_transcripcion.set(ajustes["modelo_transcripcion"])
        self.incrustar_subtitulos.set(ajustes["incrustar_subtitulos"])
        self.portada.set(ajustes["portada"])
        self.guardar_miniatura.set(ajustes["guardar_miniatura"])
        self.metadatos.set(ajustes["metadatos"])
        self.playlist.set(ajustes["playlist"])
        self.recortar.set(ajustes["recortar"])
        self.recorte_inicio.set(ajustes["recorte_inicio"])
        self.recorte_fin.set(ajustes["recorte_fin"])
        self.cookies.set(ajustes["cookies"])
        self.carpeta.set(ajustes["download_dir"])

        self.info_video.set("")
        self._info_actual = {}
        self._info_url = ""
        self._parametros_actuales = {}
        self.ultima_descarga = None
        self.linea_tiempo.limpiar()
        self.barra["value"] = 0
        self._mostrar_estado("Listo.")

        self.items_cola = []
        self._item_actual = None
        self._refrescar_cola()
        self._actualizar_boton_cola()

        if self._avanzado_visible:
            self._avanzado_visible = False
            self.marco_avanzado.grid_remove()
            self.boton_avanzado.configure(text="Opciones avanzadas ▾")
        if self._cola_visible:
            self._cola_visible = False
            self.marco_cola.grid_remove()
        self._actualizar_titulo_cola()

        for casilla, variable in (
            (self.casilla_subtitulos, self.subtitulos),
            (self.casilla_transcribir, self.transcribir_sin_subtitulos),
            (self.casilla_incrustar, self.incrustar_subtitulos),
            (self.casilla_portada, self.portada),
            (self.casilla_guardar_miniatura, self.guardar_miniatura),
            (self.casilla_metadatos, self.metadatos),
            (self.casilla_playlist, self.playlist),
            (self.casilla_recortar, self.recortar),
        ):
            self._actualizar_icono_casilla(casilla, variable)

        self._actualizar_calidad()
        self._actualizar_botones_acciones()
        self.raiz.after_idle(self._actualizar_scroll)
        self._lienzo.yview_moveto(0)
        self.entrada_url.focus_set()

    def elegir_carpeta(self) -> None:
        elegida = filedialog.askdirectory(
            parent=self.raiz,
            title="Elige la carpeta de destino",
            initialdir=self.carpeta.get() or str(config.DOWNLOAD_DIR),
        )
        if elegida:
            self.carpeta.set(elegida)

    def _validar_entrada(self) -> dict | None:
        """Valida los campos y devuelve los parámetros de descarga o None."""
        url = self.url.get().strip()
        if not url:
            messagebox.showwarning(
                "Falta la URL", "Introduce la dirección del video.", parent=self.raiz
            )
            self.entrada_url.focus_set()
            return None
        if not url_valida(url):
            messagebox.showwarning(
                "URL inválida",
                "La URL debe empezar por http:// o https:// y tener un dominio.",
                parent=self.raiz,
            )
            self.entrada_url.focus_set()
            return None

        carpeta = self.carpeta.get().strip()
        if not carpeta:
            messagebox.showwarning(
                "Falta la carpeta", "Elige una carpeta de destino.", parent=self.raiz
            )
            return None
        if not Path(carpeta).is_dir():
            messagebox.showwarning(
                "Carpeta no válida",
                f"La carpeta no existe:\n{carpeta}",
                parent=self.raiz,
            )
            return None

        recorte = None
        if self.recortar.get() and self.formato.get() != "subtitulos":
            inicio = self.recorte_inicio.get().strip()
            fin = self.recorte_fin.get().strip()
            if not (inicio and fin):
                messagebox.showwarning(
                    "Recorte incompleto",
                    "Indica tanto el inicio como el fin del recorte (mm:ss).",
                    parent=self.raiz,
                )
                return None
            try:
                if _segundos(inicio) >= _segundos(fin):
                    raise ValueError("El inicio del recorte debe ser anterior al fin.")
                duracion = None
                if self._info_url == url and self._info_actual:
                    duracion = self._info_actual.get("duracion")
                if duracion and _segundos(inicio) >= float(duracion):
                    raise ValueError(
                        "El inicio del recorte debe ser anterior al final del video "
                        f"({_duracion_larga(float(duracion))})."
                    )
            except ValueError as exc:
                messagebox.showwarning("Recorte no válido", str(exc), parent=self.raiz)
                return None
            recorte = (inicio, fin)

        necesario = None
        if self._info_url == url and self._info_actual and not self.playlist.get():
            necesario = estimar_tamano_descarga(
                self._info_actual,
                formato=self.formato.get(),
                calidad=self.calidad.get(),
                formato_audio=self.formato_audio.get(),
                bitrate_audio=self.bitrate_audio.get(),
                recorte=recorte,
            )
            if necesario:
                # Durante la unión/conversión con FFmpeg conviven el archivo
                # original y el resultado: se necesita espacio para ambos.
                necesario = int(necesario * 2)

        try:
            libre = shutil.disk_usage(carpeta).free
        except OSError:
            libre = None
        if libre is not None:
            if necesario and libre < necesario + ESPACIO_MINIMO:
                seguir = messagebox.askyesno(
                    "Poco espacio en disco",
                    f"El archivo puede necesitar hasta ~{_bytes(necesario)} "
                    f"(incluye espacio temporal para FFmpeg) y quedan "
                    f"{_bytes(libre)} libres en:\n{carpeta}\n\n¿Continuar de todos modos?",
                    parent=self.raiz,
                )
                if not seguir:
                    return None
            elif not necesario and libre < ESPACIO_MINIMO:
                seguir = messagebox.askyesno(
                    "Poco espacio en disco",
                    f"Quedan menos de 200 MB libres en:\n{carpeta}\n\n¿Continuar de todos modos?",
                    parent=self.raiz,
                )
                if not seguir:
                    return None

        return {
            "url": url,
            "formato": self.formato.get(),
            "calidad": self.calidad.get(),
            "subtitulos": bool(self.subtitulos.get()),
            "subtitulos_formato": self.subtitulos_formato.get(),
            "transcribir_sin_subtitulos": bool(self.transcribir_sin_subtitulos.get()),
            "modelo_transcripcion": self.modelo_transcripcion.get(),
            "carpeta_salida": carpeta,
            "formato_audio": self.formato_audio.get(),
            "bitrate_audio": self.bitrate_audio.get(),
            "incrustar_subtitulos": bool(self.incrustar_subtitulos.get()),
            "portada": bool(self.portada.get()),
            "guardar_miniatura": bool(self.guardar_miniatura.get()),
            "metadatos": bool(self.metadatos.get()),
            "noplaylist": not bool(self.playlist.get()),
            "recorte": recorte,
            "cookies": self.cookies.get(),
        }

    def iniciar_descarga(self) -> None:
        if self._ocupado():
            return
        parametros = self._validar_entrada()
        if parametros is None:
            return
        self._lanzar_descarga(parametros, item_id=None)

    def agregar_a_cola(self) -> None:
        parametros = self._validar_entrada()
        if parametros is None:
            return
        item = {"id": uuid.uuid4().hex, "parametros": parametros, "estado": "pendiente"}
        self.items_cola.append(item)
        self._refrescar_cola()
        self._actualizar_boton_cola()
        if not self._ocupado():
            self._siguiente_en_cola()

    def _lanzar_descarga(self, parametros: dict, item_id: str | None) -> None:
        self.cancelacion = threading.Event()
        self._evento_subs = threading.Event()
        self._respuesta_subs = False
        if item_id is None:
            self._parametros_actuales = parametros
        self._bloquear(True, mantener_formulario=item_id is not None)
        self.barra["value"] = 0
        if item_id is not None:
            self.radio_video.state(["disabled"])
            self.radio_audio.state(["disabled"])
            self.radio_subtitulos.state(["disabled"])
        self._mostrar_estado("Iniciando descarga…")
        self.hilo = threading.Thread(
            target=self._trabajar, args=(parametros, item_id), daemon=True
        )
        self.hilo.start()

    def _siguiente_en_cola(self) -> None:
        if self._ocupado():
            return
        pendiente = next((i for i in self.items_cola if i["estado"] == "pendiente"), None)
        if pendiente is None:
            self._actualizar_boton_cola()
            return
        pendiente["estado"] = "descargando"
        self._item_actual = pendiente
        self._refrescar_cola()
        self._lanzar_descarga(pendiente["parametros"], pendiente["id"])

    def cancelar_descarga(self) -> None:
        if not self._ocupado():
            return
        self.cancelacion.set()
        self.boton_cancelar.state(["disabled"])
        self._mostrar_estado("Cancelando…")

    # ------------------------------------------------------------------
    # Hilo de descarga
    # ------------------------------------------------------------------
    def _trabajar(self, parametros: dict, item_id: str | None) -> None:
        evento_subs = self._evento_subs

        def progreso(estado: dict) -> None:
            self.cola.put((PROGRESO, (item_id, dict(estado))))

        try:
            try:
                ruta = descargar(
                    **parametros,
                    al_progreso=progreso,
                    cancelacion=self.cancelacion,
                )
            except SubtitulosNoDisponibles as exc:
                # La interfaz pregunta al usuario y despierta este evento.
                self.cola.put((AVISO_SUBS, (item_id, (parametros, str(exc)))))
                evento_subs.wait()
                if not self._respuesta_subs:
                    raise DescargaCancelada(
                        "Descarga cancelada: subtítulos no disponibles."
                    ) from exc
                parametros_sin_subs = dict(parametros)
                parametros_sin_subs["subtitulos"] = False
                parametros_sin_subs["incrustar_subtitulos"] = False
                ruta = descargar(
                    **parametros_sin_subs,
                    al_progreso=progreso,
                    cancelacion=self.cancelacion,
                )
        except DescargaCancelada:
            self.cola.put((CANCELADA, (item_id, "Descarga cancelada.")))
        except ErrorDescarga as exc:
            registro.registrar_error(parametros["url"], exc)
            self.cola.put((ERROR, (item_id, str(exc))))
        except Exception as exc:  # nunca dejar la UI bloqueada
            registro.registrar_error(parametros["url"], exc)
            self.cola.put((ERROR, (item_id, f"Error inesperado: {exc}")))
        else:
            self.cola.put((FIN, (item_id, str(ruta))))

    # ------------------------------------------------------------------
    # Puente hilo → interfaz
    # ------------------------------------------------------------------
    def _programar_sondeo(self) -> None:
        if self._sondeo_activo:
            self.raiz.after(100, self._procesar_cola)

    def _procesar_cola(self) -> None:
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == PROGRESO:
                    _item_id, estado = dato  # type: ignore[misc]
                    self._aplicar_progreso(estado)
                elif tipo == INFO:
                    peticion, datos = dato  # type: ignore[misc]
                    self._aplicar_info(peticion, datos)
                elif tipo == INFO_ERROR:
                    peticion, _mensaje = dato  # type: ignore[misc]
                    if peticion == self._peticion_info:
                        self.info_video.set("")
                elif tipo == AVISO_SUBS:
                    _item_id, datos = dato  # type: ignore[misc]
                    parametros, detalle = datos
                    self._mostrar_estado("Subtítulos no disponibles…", "error")
                    self._respuesta_subs = preguntar_descargar_sin_subtitulos(
                        self.raiz,
                        parametros.get("formato", "video"),
                        str(detalle),
                    )
                    if self._respuesta_subs:
                        self._mostrar_estado("Descargando sin subtítulos…")
                    self._evento_subs.set()
                elif tipo == ACTUALIZACION:
                    manual, resultado = dato  # type: ignore[misc]
                    self._aplicar_resultado_actualizacion(bool(manual), resultado)
                elif tipo in (ERROR, CANCELADA, FIN):
                    item_id, valor = dato  # type: ignore[misc]
                    self._resolver_item(tipo, item_id, valor)
        except queue.Empty:
            pass
        finally:
            self._programar_sondeo()

    def _resolver_item(self, tipo: str, item_id: str | None, valor: str) -> None:
        item = next((i for i in self.items_cola if i["id"] == item_id), None) if item_id else None
        if tipo == ERROR:
            if item is not None:
                item["estado"] = "error"
                self._terminar("Error en la descarga.", "error")
            else:
                self._terminar(f"Error: {valor}", "error")
                messagebox.showerror("Error de descarga", str(valor), parent=self.raiz)
        elif tipo == CANCELADA:
            if item is not None:
                item["estado"] = "cancelada"
            self._terminar(valor or "Descarga cancelada.", "normal")
        else:  # FIN
            self.barra["value"] = 100
            ruta = Path(valor)
            self.ultima_descarga = ruta
            parametros = (
                item["parametros"] if item is not None else self._parametros_actuales
            )
            url_item = parametros.get("url", "")
            titulo = (
                self._info_actual.get("titulo", "")
                if url_item == self.url.get().strip()
                else ""
            )
            entrada = historial.entrada_desde_descarga(
                url_item, parametros.get("formato", "video"), ruta, titulo
            )
            self.historial = [entrada, *self.historial][: historial.MAX_ENTRADAS]
            historial.guardar_historial(self.historial)
            self._refrescar_historial_abierto()
            if item is not None:
                self.items_cola.remove(item)
                self._terminar(f"✓ Completado: {ruta.name}", "ok")
            else:
                self._terminar(f"✓ Completado: {ruta.name}", "ok")
                self._avisar_fin()
                messagebox.showinfo(
                    "Descarga completada",
                    f"Archivo guardado en:\n{valor}",
                    parent=self.raiz,
                )

    def _aplicar_progreso(self, datos: dict) -> None:
        estado = datos.get("status")
        if estado == "downloading":
            total = datos.get("total_bytes") or datos.get("total_bytes_estimate") or 0
            hecho = datos.get("downloaded_bytes") or 0
            if total:
                porcentaje = hecho * 100 / total
                self.barra["value"] = porcentaje
                texto = f"{porcentaje:.1f}%"
                if datos.get("speed"):
                    texto += f" · {_bytes(datos['speed'])}/s"
                if datos.get("eta"):
                    texto += f" · faltan {_duracion(datos['eta'])}"
            else:
                texto = f"{_bytes(hecho)} descargados"
            self._mostrar_estado(f"Descargando… {texto}")
        elif estado == "finished":
            # Se dispara por cada pista (video y audio); el posprocesado
            # avisará cuando FFmpeg empiece de verdad.
            self._mostrar_estado("Descarga completa; preparando el archivo…")
        elif estado == "postprocessing":
            self._aplicar_postprocesado(datos)
        elif estado == "transcribiendo":
            porcentaje = datos.get("porcentaje")
            if porcentaje is not None:
                self.barra["value"] = porcentaje
                self._mostrar_estado(f"Transcribiendo audio… {porcentaje:.0f}%")
            else:
                self._mostrar_estado("Transcribiendo audio…")
        elif estado == "error":
            self._mostrar_estado("Error en la descarga.", "error")

    def _aplicar_postprocesado(self, datos: dict) -> None:
        etiqueta = etiqueta_postprocesador(str(datos.get("postprocessor") or ""))
        fase = datos.get("fase")
        if fase == "inicio":
            self.barra["value"] = 0
            self._mostrar_estado(f"{etiqueta}…")
        elif fase == "progreso":
            partes: list[str] = []
            porcentaje = datos.get("percent")
            if porcentaje is not None:
                porcentaje = max(0.0, min(100.0, float(porcentaje)))
                self.barra["value"] = porcentaje
                partes.append(f"{porcentaje:.1f}%")
            salida = datos.get("out_time")
            duracion = datos.get("duracion")
            if salida is not None and duracion:
                partes.append(f"{_mmss(salida)} / {_mmss(duracion)}")
            velocidad = datos.get("speed")
            if velocidad:
                partes.append(f"{velocidad:.1f}x")
            if datos.get("eta"):
                partes.append(f"faltan {_mmss(datos['eta'])}")
            detalle = " · ".join(partes)
            self._mostrar_estado(
                f"{etiqueta}… {detalle}" if detalle else f"{etiqueta}…"
            )
        elif fase == "fin":
            self.barra["value"] = 100
            self._mostrar_estado("Preparando el archivo final…")

    def _avisar_fin(self) -> None:
        """Aviso discreto si la ventana está minimizada o en segundo plano."""
        try:
            if self.raiz.state() == "iconic":
                self.raiz.deiconify()
            self.raiz.bell()
            self.raiz.lift()
        except tk.TclError:
            pass

    def _terminar(self, mensaje: str, tipo: str = "normal") -> None:
        self._mostrar_estado(mensaje, tipo)
        self.hilo = None
        if self._item_actual is not None:
            self._item_actual = None
            self._refrescar_cola()
            if any(i["estado"] == "pendiente" for i in self.items_cola):
                self._siguiente_en_cola()
                return
        self._bloquear(False)
        self._actualizar_botones_acciones()

    # ------------------------------------------------------------------
    # Estado de la ventana
    # ------------------------------------------------------------------
    def _ocupado(self) -> bool:
        return self.hilo is not None and self.hilo.is_alive()

    def _bloquear(self, activa: bool, mantener_formulario: bool = False) -> None:
        estado_boton = ["disabled"] if activa else ["!disabled"]
        self.boton_descargar.state(estado_boton)
        self.boton_cancelar.state(["!disabled"] if activa else ["disabled"])
        self.boton_a_cola.state(estado_boton if not (activa and mantener_formulario) else ["!disabled"])
        self.boton_limpiar.state(estado_boton)
        self.boton_carpeta.state(estado_boton)
        self.boton_pegar.state(estado_boton)
        self.entrada_url.state(["disabled"] if activa and not mantener_formulario else ["!disabled"])
        self.entrada_carpeta.state(["disabled"] if activa and not mantener_formulario else ["!disabled"])
        self.boton_avanzado.state(estado_boton if not mantener_formulario else ["!disabled"])
        if activa and not mantener_formulario:
            for widget in (
                self.radio_video,
                self.radio_audio,
                self.radio_subtitulos,
                self.combo_calidad,
                self.combo_audio_formato,
                self.combo_audio_bitrate,
                self.combo_subtitulos_formato,
                self.combo_modelo_transcripcion,
                self.combo_cookies,
                self.entrada_recorte_inicio,
                self.entrada_recorte_fin,
                self.casilla_subtitulos,
                self.casilla_transcribir,
                self.casilla_incrustar,
                self.casilla_portada,
                self.casilla_guardar_miniatura,
                self.casilla_metadatos,
                self.casilla_playlist,
                self.casilla_recortar,
            ):
                widget.state(["disabled"])
        elif not activa:
            for widget in (
                self.radio_video,
                self.radio_audio,
                self.radio_subtitulos,
            ):
                widget.state(["!disabled"])
            self._actualizar_calidad()
        # En cola el formulario sigue libre para añadir más elementos.
        self._actualizar_botones_acciones()
        if activa:
            self.boton_reproducir.state(["disabled"])
            self.boton_ir.state(["disabled"])

    def _guardar_ajustes(self) -> None:
        """Persiste las preferencias para el próximo arranque."""
        ajustes = dict(config.DEFAULT_SETTINGS)
        ajustes.update(
            {
                "download_dir": self.carpeta.get().strip(),
                "mode": self.formato.get(),
                "video_quality": self.calidad.get(),
                "subtitulos": bool(self.subtitulos.get()),
                "subtitulos_formato": self.subtitulos_formato.get(),
                "transcribir_sin_subtitulos": bool(self.transcribir_sin_subtitulos.get()),
                "modelo_transcripcion": self.modelo_transcripcion.get(),
                "incrustar_subtitulos": bool(self.incrustar_subtitulos.get()),
                "portada": bool(self.portada.get()),
                "guardar_miniatura": bool(self.guardar_miniatura.get()),
                "metadatos": bool(self.metadatos.get()),
                "playlist": bool(self.playlist.get()),
                "recortar": bool(self.recortar.get()),
                "recorte_inicio": self.recorte_inicio.get().strip(),
                "recorte_fin": self.recorte_fin.get().strip(),
                "cookies": self.cookies.get(),
                "audio_format": self.formato_audio.get(),
                "audio_bitrate": self.bitrate_audio.get(),
                # La ventana principal solo se abre tras aceptar las condiciones.
                "terminos_aceptados": True,
                "buscar_actualizaciones": bool(self.buscar_actualizaciones.get()),
            }
        )
        # Si no se puede escribir (disco lleno, permisos…), la app sigue
        # funcionando: solo no recuerda los cambios en esta sesión.
        config.guardar_configuracion(ajustes)

    def _cerrar(self) -> None:
        if self._ocupado() or self.items_cola:
            salir = messagebox.askyesno(
                "Salir",
                "Hay una descarga o elementos en la cola.\n\n¿Seguro que quiere salir?",
                parent=self.raiz,
            )
            if not salir:
                return
            self.cancelacion.set()
        else:
            salir = messagebox.askyesno(
                "Salir",
                "¿Seguro que quiere salir?",
                parent=self.raiz,
            )
            if not salir:
                return
        self._guardar_ajustes()
        self._sondeo_activo = False
        if self._after_info is not None:
            try:
                self.raiz.after_cancel(self._after_info)
            except tk.TclError:
                pass
        if self._after_actualizaciones is not None:
            try:
                self.raiz.after_cancel(self._after_actualizaciones)
            except tk.TclError:
                pass
        self.raiz.destroy()


# ----------------------------------------------------------------------
# Acciones sobre el sistema operativo
# ----------------------------------------------------------------------
def etiqueta_descarga_sin_subtitulos(formato: str) -> str:
    """Texto del botón que acepta continuar sin subtítulos."""
    if formato == "audio":
        return "Descargar solo el audio"
    return "Descargar solo el video"


def motivo_subtitulos_no_disponibles(detalle: str) -> str:
    """Resumen en español del fallo de subtítulos devuelto por yt-dlp."""
    texto = detalle.lower()
    if "429" in texto:
        return "El servicio respondió 429 (demasiadas peticiones)."
    if "ffmpeg" in texto or "ffprobe" in texto:
        return "No se pudieron convertir los subtítulos con FFmpeg."
    return (
        "Puede que el video no tenga subtítulos en español o inglés, "
        "o que el servicio no los haya entregado."
    )


def preguntar_descargar_sin_subtitulos(
    raiz: tk.Misc, formato: str = "video", detalle: str = ""
) -> bool:
    """Pregunta si continuar sin subtítulos. True = descargar solo el medio."""
    etiqueta = etiqueta_descarga_sin_subtitulos(formato)
    motivo = motivo_subtitulos_no_disponibles(detalle)
    que = "el audio" if formato == "audio" else "el video"

    dialogo = tk.Toplevel(raiz)
    dialogo.withdraw()
    dialogo.title("Subtítulos no disponibles")
    dialogo.configure(bg=FONDO)
    dialogo.transient(raiz)
    dialogo.resizable(False, False)

    marco = ttk.Frame(dialogo, padding=(20, 16))
    marco.pack(fill="both", expand=True)
    ttk.Label(
        marco,
        text="Subtítulos no disponibles",
        style="Seccion.TLabel",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        marco,
        text=f"No se pudieron descargar los subtítulos.\n\n{motivo}",
        justify="left",
        wraplength=440,
        padding=(0, 8, 0, 6),
    ).pack(anchor="w")
    pregunta = ttk.Label(
        marco,
        text=f"¿Quieres descargar solo {que} sin subtítulos?",
        style="TLabel",
        foreground=TEXTO,
        justify="left",
        wraplength=440,
    )
    pregunta.pack(anchor="w", pady=(0, 14))

    resultado = {"aceptar": False}

    def aceptar(_evento=None) -> None:
        resultado["aceptar"] = True
        dialogo.destroy()

    def rechazar(_evento=None) -> None:
        dialogo.destroy()

    botones = ttk.Frame(marco)
    botones.pack(fill="x")
    boton_aceptar = ttk.Button(
        botones,
        text=etiqueta,
        style="Descargar.TButton",
        command=aceptar,
    )
    boton_aceptar.pack(side="left", padx=(0, 8))
    ttk.Button(
        botones,
        text="Cancelar descarga",
        style="Secundario.TButton",
        command=rechazar,
    ).pack(side="left")

    dialogo.protocol("WM_DELETE_WINDOW", rechazar)
    dialogo.bind("<Escape>", rechazar)
    dialogo.bind("<Return>", aceptar)

    dialogo.update_idletasks()
    try:
        x = raiz.winfo_rootx() + max(
            0, (raiz.winfo_width() - dialogo.winfo_reqwidth()) // 2
        )
        y = raiz.winfo_rooty() + max(
            0, (raiz.winfo_height() - dialogo.winfo_reqheight()) // 2
        )
        dialogo.geometry(f"+{x}+{y}")
    except tk.TclError:
        pass

    dialogo.deiconify()
    dialogo.grab_set()
    boton_aceptar.focus_set()
    dialogo.wait_window()
    return resultado["aceptar"]


URL_VLC = "https://www.videolan.org/vlc/"

# Formatos de video/audio que se abren con VLC cuando está instalado.
EXTENSIONES_MEDIA = frozenset(
    {
        ".mp4", ".m4v", ".mkv", ".webm", ".mov", ".avi", ".wmv", ".flv",
        ".ts", ".m2ts", ".mpg", ".mpeg", ".3gp", ".ogv",
        ".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wav", ".flac",
        ".wma", ".mka",
    }
)


def _rutas_vlc() -> list[Path]:
    """Rutas típicas de instalación de VLC en Windows."""
    if sys.platform != "win32":
        return []
    rutas: list[Path] = []
    for variable, sufijo in (
        ("PROGRAMFILES", ("VideoLAN", "VLC", "vlc.exe")),
        ("PROGRAMFILES(X86)", ("VideoLAN", "VLC", "vlc.exe")),
        ("LOCALAPPDATA", ("Programs", "VideoLAN", "VLC", "vlc.exe")),
    ):
        base = os.environ.get(variable)
        if base:
            rutas.append(Path(base).joinpath(*sufijo))
    return rutas


def buscar_vlc() -> Path | None:
    """Devuelve ``vlc.exe`` si VLC está instalado en Windows; si no, ``None``."""
    if sys.platform != "win32":
        return None
    for ruta in _rutas_vlc():
        if ruta.is_file():
            return ruta
    en_path = shutil.which("vlc")
    if en_path:
        return Path(en_path)
    try:
        import winreg
    except ImportError:
        return None
    subclave = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\vlc.exe"
    for raiz in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(raiz, subclave) as clave:
                valor, _tipo = winreg.QueryValueEx(clave, None)
        except OSError:
            continue
        ruta = Path(str(valor).strip().strip('"'))
        if ruta.is_file():
            return ruta
    return None


def abrir_archivo(ruta: Path) -> None:
    """Abre el archivo con VLC si está instalado; si no, con el predeterminado.

    VLC Media Player gestiona mejor que el reproductor nativo de Windows los
    códecs habituales de los videos descargados (VP9, AV1, Opus, MKV…). Las
    carpetas y los archivos que no son multimedia siguen con el sistema.
    """
    ruta = Path(ruta)
    if sys.platform == "win32":
        if ruta.is_file() and ruta.suffix.lower() in EXTENSIONES_MEDIA:
            vlc = buscar_vlc()
            if vlc is not None:
                subprocess.Popen([str(vlc), str(ruta)])
                return
        os.startfile(str(ruta))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta)])


def mostrar_en_carpeta(ruta: Path) -> None:
    """Abre el explorador con el archivo seleccionado."""
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(ruta)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", str(ruta)])
    else:
        subprocess.Popen(["xdg-open", str(ruta.parent)])


# ----------------------------------------------------------------------
# Utilidades de formato (solo texto)
# ----------------------------------------------------------------------
def _idiomas_disponibles(codigos: list[str]) -> list[str]:
    """Filtra los idiomas pedidos (es, en) de la lista que devuelve yt-dlp."""
    presentes: list[str] = []
    for base in ("es", "en"):
        if any(
            codigo.lower() == base
            or codigo.lower().startswith((base + "-", base + "_"))
            for codigo in codigos
        ):
            presentes.append(base)
    return presentes


def resumen_subtitulos(datos: dict, transcribir: bool = False) -> str:
    """Texto breve sobre subtítulos/transcripción disponible en la vista previa."""
    manuales = _idiomas_disponibles(datos.get("subtitulos") or [])
    automaticos = _idiomas_disponibles(datos.get("automaticos") or [])
    if manuales and automaticos:
        return (
            f"Subtítulos manuales: {', '.join(manuales)} · "
            f"automáticos: {', '.join(automaticos)}"
        )
    if manuales:
        return f"Subtítulos disponibles: {', '.join(manuales)} (manuales)"
    if automaticos:
        return (
            "Sin subtítulos manuales · "
            f"transcripción automática: {', '.join(automaticos)}"
        )
    if transcribir:
        return "Sin subtítulos en es/en · se transcribirá el audio con Whisper"
    return "Sin subtítulos ni transcripción en es/en"


def _bytes(cantidad: float) -> str:
    unidades = ("B", "KiB", "MiB", "GiB")
    valor = float(cantidad)
    for unidad in unidades:
        if valor < 1024 or unidad == unidades[-1]:
            return f"{valor:.1f} {unidad}"
        valor /= 1024
    return f"{valor:.1f} GiB"


def _duracion(segundos: float) -> str:
    total = int(segundos)
    return f"{total // 60:02d}:{total % 60:02d}"


MESES_CORTOS = (
    "ene",
    "feb",
    "mar",
    "abr",
    "may",
    "jun",
    "jul",
    "ago",
    "sep",
    "oct",
    "nov",
    "dic",
)


def _etiqueta_fecha(fecha_iso: str, hoy: date | None = None) -> str:
    """Convierte una fecha ISO en una cabecera legible al estilo de Chromium."""
    referencia = hoy or date.today()
    try:
        dia = datetime.fromisoformat(str(fecha_iso)).date()
    except ValueError:
        return "Sin fecha"
    diferencia = (referencia - dia).days
    if diferencia == 0:
        return "Hoy"
    if diferencia == 1:
        return "Ayer"
    return f"{dia.day} {MESES_CORTOS[dia.month - 1]} {dia.year}"


def _filtrar_historial(
    entradas: list[dict], consulta: str
) -> list[tuple[int, dict]]:
    """Filtra el historial conservando el índice original de cada entrada."""
    termino = consulta.strip().lower()
    resultado: list[tuple[int, dict]] = []
    for indice, entrada in enumerate(entradas):
        if not termino:
            resultado.append((indice, entrada))
            continue
        ruta_nombre = Path(entrada.get("ruta", "")).name
        campos = (
            entrada.get("titulo", ""),
            ruta_nombre,
            entrada.get("url", ""),
            entrada.get("formato", ""),
        )
        if any(termino in str(c).lower() for c in campos):
            resultado.append((indice, entrada))
    return resultado


def _agrupar_historial(
    entradas_con_indice: list[tuple[int, dict]], hoy: date | None = None
) -> list[tuple[str, list[tuple[int, dict]]]]:
    """Agrupa entradas por día manteniendo el orden recibido."""
    grupos: dict[str, list[tuple[int, dict]]] = {}
    for indice, entrada in entradas_con_indice:
        etiqueta = _etiqueta_fecha(str(entrada.get("fecha", "")), hoy=hoy)
        grupos.setdefault(etiqueta, []).append((indice, entrada))
    return list(grupos.items())


def _etiqueta_menu_historial(entrada: dict, limite: int = 44) -> str:
    """Texto corto para un elemento del submenú de historial."""
    ruta = Path(entrada.get("ruta", ""))
    nombre = str(entrada.get("titulo") or ruta.name or entrada.get("url", "")).strip()
    if len(nombre) > limite:
        return nombre[: limite - 1].rstrip() + "…"
    return nombre


def _duracion_larga(segundos: float) -> str:
    total = int(segundos)
    horas, resto = divmod(total, 3600)
    minutos, segs = divmod(resto, 60)
    if horas:
        return f"{horas}:{minutos:02d}:{segs:02d}"
    return f"{minutos}:{segs:02d}"


def _texto_terminos() -> str:
    """Lee las condiciones de uso empaquetadas junto al ejecutable."""
    for nombre in ("TERMS_OF_USE.txt", "TERMS_OF_USE.md"):
        try:
            return (config.BASE_DIR / nombre).read_text(encoding="utf-8")
        except OSError:
            continue
    return (
        "No se encontró el archivo de condiciones de uso.\n\n"
        "El uso de esta aplicación implica que aceptas que eres el único "
        "responsable del contenido que descargues y de cumplir los derechos "
        "de autor, los términos de servicio de cada plataforma y la ley de "
        "tu país. La aplicación se proporciona «tal cual», sin garantías, y "
        "el titular no responde de los daños derivados de su uso."
    )


def aceptar_terminos(raiz: tk.Tk) -> bool:
    """Muestra las condiciones de uso en el primer arranque.

    Devuelve True solo si el usuario pulsa «Acepto las condiciones». Cerrar
    la ventana o pulsar «No acepto» equivale a rechazarlas.
    """
    dialogo = tk.Toplevel(raiz)
    dialogo.withdraw()
    dialogo.title("Condiciones de uso")
    dialogo.configure(bg=FONDO)
    dialogo.transient(raiz)
    dialogo.resizable(False, False)

    marco = ttk.Frame(dialogo, padding=(20, 16))
    marco.pack(fill="both", expand=True)
    ttk.Label(
        marco,
        text="Condiciones de uso y descargo de responsabilidad",
        style="Seccion.TLabel",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        marco,
        text=(
            "Para usar la aplicación debes leer y aceptar las condiciones. "
            "Eres el único responsable del contenido que descargues."
        ),
        justify="left",
        wraplength=600,
        padding=(0, 8, 0, 8),
    ).pack(anchor="w")

    contenedor = ttk.Frame(marco)
    contenedor.pack(fill="both", expand=True)
    texto = tk.Text(
        contenedor,
        width=78,
        height=20,
        wrap="word",
        bg=CAMPO,
        fg=TEXTO,
        insertbackground=TEXTO,
        selectbackground=MORADO,
        relief="flat",
        borderwidth=0,
        padx=10,
        pady=8,
        font=("Segoe UI", 9),
    )
    barra = ttk.Scrollbar(contenedor, orient="vertical", command=texto.yview)
    texto.configure(yscrollcommand=barra.set)
    texto.grid(row=0, column=0, sticky="nsew")
    barra.grid(row=0, column=1, sticky="ns")
    contenedor.columnconfigure(0, weight=1)
    contenedor.rowconfigure(0, weight=1)
    texto.insert("1.0", _texto_terminos())
    texto.configure(state="disabled")

    resultado = {"aceptar": False}

    def aceptar(_evento=None) -> None:
        resultado["aceptar"] = True
        dialogo.destroy()

    def rechazar(_evento=None) -> None:
        dialogo.destroy()

    botones = ttk.Frame(marco)
    botones.pack(fill="x", pady=(14, 0))
    boton_aceptar = ttk.Button(
        botones,
        text="Acepto las condiciones",
        style="Descargar.TButton",
        command=aceptar,
    )
    boton_aceptar.pack(side="left", padx=(0, 8))
    ttk.Button(
        botones,
        text="No acepto",
        style="Secundario.TButton",
        command=rechazar,
    ).pack(side="left")

    dialogo.protocol("WM_DELETE_WINDOW", rechazar)

    dialogo.update_idletasks()
    try:
        x = max(0, (dialogo.winfo_screenwidth() - dialogo.winfo_reqwidth()) // 2)
        y = max(0, (dialogo.winfo_screenheight() - dialogo.winfo_reqheight()) // 3)
        dialogo.geometry(f"+{x}+{y}")
    except tk.TclError:
        pass

    dialogo.deiconify()
    dialogo.grab_set()
    boton_aceptar.focus_set()
    dialogo.wait_window()
    return resultado["aceptar"]


def ejecutar() -> None:
    """Crea la ventana y arranca el bucle de eventos."""
    raiz = tk.Tk()
    raiz.withdraw()
    ajustes = config.cargar_configuracion()
    if not ajustes.get("terminos_aceptados"):
        if not aceptar_terminos(raiz):
            raiz.destroy()
            return
        ajustes["terminos_aceptados"] = True
        config.guardar_configuracion(ajustes)
    raiz.deiconify()
    Aplicacion(raiz)
    raiz.mainloop()
