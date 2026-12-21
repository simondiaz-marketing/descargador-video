# Descargador de video

Aplicación de escritorio local (Python + Tkinter) para descargar video o audio
desde YouTube y otros sitios compatibles con [yt-dlp](https://github.com/yt-dlp/yt-dlp).
No abre puertos ni servidores: todo se ejecuta en tu equipo.

Versión actual: **0.1.0**.

## Instalación en Windows (instalador)

1. Descarga `DescargadorVideo-Setup.exe` desde la sección **Releases** de este
   repositorio. El instalador no se guarda dentro del código fuente.
2. Ejecuta el instalador. Es una instalación **por usuario**: no pide
   administrador ni UAC y, de forma predeterminada, instala en
   `%LOCALAPPDATA%\Programs\DescargadorVideo`.
3. Crea accesos directos en el menú Inicio y en el escritorio (este último se
   puede desmarcar durante la instalación).
4. Para desinstalar, usa **Configuración → Aplicaciones** o el desinstalador de
   la carpeta de instalación. El desinstalador elimina el programa y los
   accesos directos, pero **no borra** tus datos de `%APPDATA%` ni tus
   descargas.

Requisitos del instalador: Windows de 64 bits. El ejecutable instalado no
necesita tener Python instalado.

### Aviso de SmartScreen y antivirus

El ejecutable está empaquetado con PyInstaller y no está firmado digitalmente.
Es habitual que SmartScreen muestre un aviso como «Windows protegió tu PC» o
que el antivirus marque el archivo la primera vez. Si descargaste el instalador
de la sección oficial de Releases, puedes comprobar su integridad con el
SHA-256 publicado en la Release:

```bash
sha256sum DescargadorVideo-Setup.exe
```

Para continuar con el aviso de SmartScreen, pulsa **Más información → Ejecutar
de todos modos** solo si el hash coincide. No es necesario desactivar la
protección del sistema.

### FFmpeg (dependencia externa)

**FFmpeg no va incluido** en el instalador ni en el ejecutable. Es necesario
para convertir audio a MP3/M4A/OPUS/WAV y para unir video y audio. Instálalo
por separado, por ejemplo:

```bash
winget install yt-dlp.FFmpeg
```

También puedes descargarlo desde [ffmpeg.org](https://ffmpeg.org/download.html)
y agregarlo al `PATH`, o copiar `ffmpeg.exe` y `ffprobe.exe` junto al ejecutable
de la aplicación (o en una subcarpeta `bin/` a su lado).

Orden de búsqueda de `ffmpeg.exe` en el código:

1. Junto al ejecutable (`ffmpeg.exe` en la carpeta de la aplicación).
2. En la subcarpeta `bin/` junto al ejecutable.
3. En el `PATH` del sistema.

## Ubicación de los datos

Los datos de usuario se guardan fuera de la carpeta de instalación. La
aplicación crea las carpetas automáticamente si no existen:

| Dato | Ruta predeterminada |
|---|---|
| Configuración | `%APPDATA%\DescargadorVideo\config.json` |
| Historial | `%APPDATA%\DescargadorVideo\historial.json` |
| Registro de errores | `%APPDATA%\DescargadorVideo\errores.log` (se rota a `errores.log.old` al superar 1 MB) |
| Descargas | `%USERPROFILE%\Downloads\DescargadorVideo` |

- `%APPDATA%` es la carpeta Roaming del perfil del usuario y `%USERPROFILE%` es
  la carpeta personal del usuario.
- La carpeta de descargas se puede cambiar desde la aplicación; la ruta elegida
  se guarda en `config.json`.
- `config.json`, `historial.json`, `errores.log` y `downloads/` **no** se crean
  en la carpeta de instalación ni junto al ejecutable.
- Si no existe `config.json`, la aplicación usa `config.example.json` como
  plantilla y luego aplica los valores por defecto. `config.example.json` no
  contiene rutas personales. El `config.json` real es local y está ignorado
  por Git; no se debe publicar.
- Desinstalar la aplicación no elimina `%APPDATA%\DescargadorVideo` ni la
  carpeta de descargas.

## Uso desde el código fuente

Requisitos para desarrollo:

- Python 3.11 o superior (probado con 3.14.11)
- Tkinter (incluido en la instalación estándar de Python en Windows)
- FFmpeg en el `PATH` o junto al ejecutable (ver arriba)

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python main.py
```

## Estructura del proyecto

```text
main.py                        Punto de entrada
app/config.py                  Rutas, ajustes por defecto y persistencia
app/downloader.py              Lógica de descarga (yt-dlp y FFmpeg)
app/historial.py               Historial persistente
app/registro.py                Registro de errores
app/ui.py                      Interfaz Tkinter
assets/                        Icono y casillas del tema oscuro
config.example.json            Plantilla de configuración sin datos personales
DescargadorVideo.spec          Especificación de PyInstaller
installer/DescargadorVideo.iss Script de Inno Setup
docs/build_log.md              Registro de construcción y verificación
tests/                         Pruebas automatizadas
downloads/                     Solo marcador; las descargas reales van a la carpeta del usuario
```

## Interfaz

Tema oscuro (`ttk` con tema `clam`): fondo `#111317`, acentos morados
`#7d5fff`, barra y estado completado en verde. Recursos en `assets/`:
`icon.ico`, `icon.png`, `check_on.png`, `check_off.png`. Todos los controles
clicables muestran cursor de mano y cambio de color al pasar el ratón;
**Descargar** tiene una transición suave de color.

Además del formulario (URL con botón **Pegar**, vista previa con título, canal,
duración y subtítulos disponibles, píldoras de formato, calidad, audio y
subtítulos, carpeta de destino y **Opciones avanzadas** desplegables):

- **Descargar** inicia una descarga directa; **Cancelar** la detiene.
- **Añadir a la cola** encola la URL para descargarla después; la pestaña
  **Cola** permite quitar, reintentar o vaciar los elementos y se procesan en
  serie, uno detrás de otro.
- La pestaña **Historial** guarda las últimas 50 descargas (`historial.json`);
  doble clic abre el archivo y hay botones para reproducir, ir al archivo o
  quitarlo.
- Tras una descarga correcta se habilitan **Reproducir** (reproductor
  predeterminado) e **Ir a la carpeta del video** (abre el Explorador con el
  archivo seleccionado). No se abre ninguna ventana automáticamente: solo
  cuando pulsas el botón.
- **Opciones avanzadas**:
  - **Incrustar subtítulos** en el video (cuando hay subtítulos disponibles).
  - **Incrustar portada (miniatura)** en el MP4/audio.
  - **Guardar miniatura como imagen** (JPG/PNG/WebP) en la carpeta de descarga.
  - **Metadatos** (título, artista, etc.).
  - **Playlist completa** (por defecto solo se descarga el video de la URL).
  - **Recortar**: casilla + **línea temporal** que se precarga con la duración
    real del video al pegar la URL; arrastra los dos tiradores para elegir
    inicio y fin (los campos `mm:ss` / `hh:mm:ss` se actualizan solos).
  - **Cookies del navegador**: solo hace falta para videos privados, de
    miembros o con restricción de edad. La app reutiliza la sesión ya iniciada
    en Chrome, Edge o Firefox (no pide contraseñas ni guarda tus cookies).
    Déjalo en «ninguno» para videos públicos; si falla, cierra ese navegador.
- Si queda poco espacio libre (< 200 MB) se pide confirmación antes de bajar.
- Los errores se guardan con traza en `errores.log` (se rota a
  `errores.log.old` al superar 1 MB).

## Formatos de descarga

- **Video (MP4)**: se prefiere H.264 + AAC (compatible con reproductores de
  Windows, TVs y editores). Si la calidad elegida no tiene H.264 (1440/2160 en
  YouTube), se usa el mejor video disponible (VP9/AV1) con audio AAC.
- **Audio**: `bestaudio` convertido con FFmpeg a MP3, M4A, OPUS o WAV y bitrate
  128/192/320 kbps (WAV ignora el bitrate).
- **Solo subtítulos**: descarga únicamente subtítulos/transcripción en
  español e inglés, en SRT, VTT o TXT. Se pueden incrustar en el video o añadir
  la miniatura como portada y metadatos (FFmpeg).

## Pruebas

```bash
source .venv/Scripts/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q -p no:cacheprovider
```

Las pruebas de `tests/` no hacen descargas reales: cubren las opciones de
yt-dlp, la clasificación de errores, la lectura/escritura de `config.json` y
`historial.json`, y comprueban que el código no abre sockets ni servidores.

## Compilación desde el código

Las instrucciones usan Git Bash en Windows. Instalar las dependencias de
desarrollo y de empaquetado dentro del entorno virtual solo es necesario para
compilar o probar; el usuario final no las necesita.

### 1. Preparar el entorno

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pip install -r requirements-build.txt
python -m pytest -q -p no:cacheprovider
```

### 2. Generar el ejecutable con PyInstaller

```bash
pyinstaller --noconfirm --clean DescargadorVideo.spec
```

El `.spec` genera la carpeta `dist/DescargadorVideo/` con
`DescargadorVideo.exe`, `_internal/yt_dlp`, los recursos de `assets/` y
`config.example.json`. El ejecutable no necesita Python instalado, pero sí
FFmpeg externo.

`dist/` y `build/` están ignorados por Git y se regeneran con el comando
anterior. No publiques esas carpetas en el repositorio.

### 3. Generar el instalador con Inno Setup

Instala **Inno Setup 6** (probado con 6.7.4) con el idioma español. Desde la
raíz del proyecto:

```bash
# Si ISCC.exe está en el PATH:
ISCC.exe installer/DescargadorVideo.iss

# Instalación por usuario de Inno Setup en Windows (Git Bash):
"$LOCALAPPDATA/Programs/Inno Setup 6/ISCC.exe" installer/DescargadorVideo.iss
```

El resultado es `installer/Output/DescargadorVideo-Setup.exe`. Esa carpeta y
los `.exe` están ignorados por Git: el instalador se publica como **asset de
una Release de GitHub**, no como archivo del repositorio. Calcula su hash para
la Release con:

```bash
sha256sum installer/Output/DescargadorVideo-Setup.exe
```

El script `installer/DescargadorVideo.iss` copia todo el contenido de
`dist/DescargadorVideo/`, crea los accesos directos, incluye el desinstalador y
no borra los datos del usuario. Si cambias código, recursos o el `.spec`,
vuelve a generar `dist/` antes de recompilar el instalador.

## Licencias y componentes de terceros

- **yt-dlp**: se distribuye bajo la licencia **Unlicense** (dedicación al dominio
  público). Consulta el proyecto [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp)
  para el texto completo.
- **FFmpeg**: es una dependencia externa y **no se empaqueta** con la
  aplicación. La build detectada durante el empaquetado fue
  `win64-gpl` (GPLv3, `N-129398-gbfce5ca571-20261129`). Si el usuario instala
  otra build, prevalecen los términos de esa build. Si en el futuro se
  distribuyera FFmpeg junto con la aplicación, habría que cumplir la GPLv3
  (incluir avisos y licencia, y ofrecer el código fuente correspondiente).
- **Python, Tkinter y las dependencias empaquetadas**: cada componente mantiene
  su propia licencia. El ejecutable de PyInstaller incluye el intérprete de
  Python y las bibliotecas de yt-dlp instaladas en el entorno de compilación.
