# Descargador de video

Aplicación de escritorio local (Python + Tkinter) para descargar video o audio
desde YouTube y otros sitios compatibles con [yt-dlp](https://github.com/yt-dlp/yt-dlp).
No abre puertos ni servidores: todo se ejecuta en tu equipo.

Versión actual: **0.3.1**.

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
necesita tener Python ni FFmpeg instalados: ambos van incluidos.

### Actualizar desde una versión anterior

Para actualizar, descarga el instalador de la Release más reciente y ejecútalo
encima de la instalación actual. **No hace falta desinstalar antes**: el
instalador reconoce la aplicación por su identificador estable, reemplaza los
archivos del programa y conserva tus ajustes en `%APPDATA%\DescargadorVideo`,
tu historial y tus descargas. La versión nueva aparece en el título de la
ventana y en **Configuración → Aplicaciones**.

La aplicación avisa cuando hay una versión nueva publicada en la sección
**Releases** de GitHub:

- **Comprobación automática:** al iniciar consulta la última Release.
  Está activada por defecto y se puede desactivar en el menú
  **⋮ → Avisar de versiones nuevas al iniciar** o poniendo
  `"buscar_actualizaciones": false` en `config.json`.
- **Comprobación manual:** **⋮ → Buscar actualizaciones…**.
- Si hay una versión más reciente, la app muestra un aviso con las novedades y
  ofrece **abrir la página de la Release** para descargar el instalador. No
  descarga ni ejecuta nada por sí sola.
- La consulta solo lee la API pública de GitHub
  (`https://api.github.com/repos/simondiaz-marketing/descargador-video/releases/latest`).
  La petición se identifica solo como `DescargadorVideo`, sin la versión
  instalada ni identificadores del equipo. Como en cualquier petición web,
  GitHub ve la IP pública del usuario y la fecha de la consulta; la app no
  envía ajustes, historial, URLs descargadas ni datos personales, y el
  desarrollador no recibe esa información.
- Si no hay conexión o GitHub no responde, la comprobación automática falla en
  silencio y la app sigue funcionando. La comprobación no guarda ningún archivo
  de estado.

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

### FFmpeg incluido

El instalador incluye **FFmpeg 9.1** (build GPLv3 `essentials` de gyan.dev) en
la subcarpeta `bin\` de la instalación, junto con `ffmpeg.exe` y `ffprobe.exe`.
No hace falta instalarlo por separado ni modificar el `PATH`.

FFmpeg se usa para convertir audio a MP3/M4A/OPUS/WAV y para unir video y audio.
La aplicación busca `ffmpeg.exe` en este orden:

1. Junto al ejecutable (`ffmpeg.exe` en la carpeta de la aplicación).
2. En la subcarpeta `bin/` junto al ejecutable (donde lo instala el instalador).
3. En el `PATH` del sistema.

Al ejecutar desde el código fuente sin la carpeta `bin/`, instala FFmpeg aparte
o coloca `ffmpeg.exe` y `ffprobe.exe` en `bin/` (ver Compilación).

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
- FFmpeg incluido en el instalador; para ejecutar desde el código, FFmpeg en el
  `PATH` o en `bin/` (ver arriba)

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
python main.py
```

## Estructura del proyecto

```text
main.py                        Punto de entrada
app/actualizaciones.py         Aviso de nuevas Releases en GitHub (solo consulta)
app/config.py                  Rutas, ajustes por defecto y persistencia
app/downloader.py              Lógica de descarga (yt-dlp y FFmpeg)
app/historial.py               Historial persistente
app/registro.py                Registro de errores
app/ui.py                      Interfaz Tkinter
assets/                        Icono y casillas del tema oscuro
bin/                           FFmpeg y FFprobe locales para empaquetar (ignorada por Git)
config.example.json            Plantilla de configuración sin datos personales
LICENSE                        Licencia MIT del código propio
TERMS_OF_USE.md                Condiciones de uso y responsabilidad del usuario
TERMS_OF_USE.txt               Misma versión en texto plano para el instalador
THIRD_PARTY_NOTICES.md         Avisos y licencias de componentes de terceros
licenses/                      Textos completos de licencias de terceros
DescargadorVideo.spec          Especificación de PyInstaller
installer/DescargadorVideo.iss Script de Inno Setup
docs/build_log.md              Registro de construcción y verificación
tests/                         Pruebas automatizadas
downloads/                     Solo marcador; las descargas reales van a la carpeta del usuario
```

## Interfaz

![Interfaz de Descargador de video](interfaz.png)

Tema oscuro (`ttk` con tema `clam`): fondo `#111317`, acentos morados
`#7d5fff`, barra y estado completado en verde. Recursos en `assets/`:
`icon.ico`, `icon.png`, `check_on.png`, `check_off.png`. Todos los controles
clicables muestran cursor de mano y cambio de color al pasar el ratón;
**Descargar** tiene una transición suave de color.

Además del formulario (URL con botón **Pegar**, vista previa con título, canal,
duración y subtítulos disponibles, píldoras de formato, calidad, audio y
subtítulos, carpeta de destino y **Opciones avanzadas** desplegables):

- **Descargar** inicia una descarga directa; **Cancelar** la detiene, incluso
  durante el posprocesado con FFmpeg (unión de video y audio, conversión a
  audio, metadatos…), que se corta y elimina el archivo temporal a medias.
- Durante el posprocesado la barra muestra el avance real de FFmpeg
  (porcentaje, tiempo procesado, velocidad y tiempo restante), calculado sobre
  la duración del video o del tramo recortado.

- **Añadir a la cola** encola la URL para descargarla después; la pestaña
  **Cola** permite quitar, reintentar o vaciar los elementos y se procesan en
  serie, uno detrás de otro.
- La pestaña **Historial** guarda las últimas 50 descargas (`historial.json`);
  doble clic abre el archivo y hay botones para reproducir, ir al archivo o
  quitarlo.
- Tras una descarga correcta se habilitan **Reproducir** e **Ir a la carpeta
  del video** (abre el Explorador con el archivo seleccionado). No se abre
  ninguna ventana automáticamente: solo cuando pulsas el botón. **Reproducir**
  usa **VLC Media Player** si está instalado y, si no, el reproductor
  predeterminado de Windows (ver más abajo).
- Los **subtítulos están desactivados por defecto** para reducir peticiones y
  evitar límites de YouTube. Si los activas y fallan al descargarse o
  convertirse (por ejemplo, error 429), la app muestra un aviso y permite
  **descargar solo el video (o audio)** sin subtítulos o cancelar la descarga.
  Si no hay subtítulos en la plataforma (TikTok, Instagram, X…), la app
  **transcribe el audio localmente con Whisper** (faster-whisper) usando el
  modelo elegido en Opciones avanzadas (`tiny`, `base`, `small`, `medium` o
  `large-v3`; por defecto `base`). La primera vez que se usa un modelo se
  descarga desde internet y se guarda en la caché del usuario; la transcripción
  se genera en SRT, VTT o TXT según el formato elegido y funciona en CPU.
- **Opciones avanzadas**:
  - **Transcribir el audio con Whisper si no hay subtítulos**: activado por
    defecto; se puede desactivar o cambiar el modelo.
  - **Incrustar subtítulos** en el video (cuando hay subtítulos disponibles).
  - **Incrustar portada (miniatura)** en el video MP4. Si no se marca también
    «Guardar miniatura», la imagen temporal se borra tras incrustarla.
  - **Guardar miniatura como imagen (PNG)** en la carpeta de descarga. Si el
    sitio sirve la miniatura con otra extensión (por ejemplo `.image` en
    TikTok o `.webp` en YouTube), se convierte a un PNG real con FFmpeg. Se
    puede combinar con «Incrustar portada» para conservar el PNG y usarlo como
    carátula.
  - **Metadatos** (título, artista, fecha, comentario, género y descripción)
    en video y audio (MP3, M4A, OPUS y WAV).
  - **Playlist completa**: por defecto solo se descarga el primer video, tanto
    en URLs de video con lista (`watch?v=…&list=…`) como en URLs de lista
    (`playlist?list=…`). Al marcarla se descargan todos los elementos de la
    lista en la carpeta de destino.
  - **Recortar**: casilla + **línea temporal** que se precarga con la duración
    real del video al pegar la URL; arrastra los dos tiradores para elegir
    inicio y fin (los campos `mm:ss` / `hh:mm:ss` se actualizan solos). El
    inicio debe ser anterior al final y al final del video; si el fin supera
    la duración, el corte termina en el final del video. Si la duración se
    conoce, la app avisa antes de descargar cuando el inicio es igual o
    posterior al final. El recorte se aplica a video y audio.
  - **Cookies del navegador**: solo hace falta para videos privados, de
    miembros o con restricción de edad. La app reutiliza la sesión ya iniciada
    en Chrome, Edge o Firefox (no pide contraseñas ni guarda tus cookies).
    Déjalo en «ninguno» para videos públicos; si falla, cierra ese navegador.
- Antes de descargar se estima el tamaño del archivo (video, audio o recorte)
  a partir de los formatos del sitio y se compara con el espacio libre; si no
  alcanza para el archivo más el espacio temporal que necesita FFmpeg, se pide
  confirmación. Si el disco se llena durante la descarga o justo antes de unir
  video y audio, la descarga se detiene con un error claro en lugar de fallar a
  medias.
- Si queda poco espacio libre (< 200 MB) se pide confirmación antes de bajar.
- Los errores se guardan con traza en `errores.log` (se rota a
  `errores.log.old` al superar 1 MB). Si FFmpeg falla al procesar el archivo
  (por ejemplo, un recorte fuera de la duración), se muestra un error de
  procesado; el aviso de «FFmpeg no está disponible» queda reservado para
  cuando realmente falta el binario.

## Reproducción de los videos descargados

Para reproducir los archivos descargados se recomienda **VLC Media Player**
(https://www.videolan.org/vlc/), porque incluye sus propios códecs y gestiona
mejor que el reproductor nativo de Windows los formatos que puede generar la
descarga: VP9 o AV1 en 1440p/2160p, audio Opus o AAC, contenedores MKV o
cualquier combinación que el reproductor nativo no siempre decodifica.

- Si VLC está instalado, el botón **Reproducir** (en la ventana principal, en
  el **Historial** y en las descargas recientes del menú) lo abre con VLC.
  Se detecta en las rutas habituales de Windows (`Program Files`,
  `Program Files (x86)` y `%LOCALAPPDATA%\Programs`), en el `PATH` o en el
  registro de Windows.
- Si VLC no está instalado, o para archivos que no son de audio/video, se usa
  el reproductor predeterminado del sistema. El menú **⋮** muestra si VLC está
  detectado o, en caso contrario, un acceso directo a su página de descarga.
- Los videos en MP4 con H.264 + AAC (la opción preferida para 1080p o menos)
  también suelen reproducirse sin problemas en el reproductor nativo de
  Windows; VLC es especialmente útil con las calidades altas y otros formatos.

## Formatos de descarga

- **Video (MP4)**: se prefiere H.264 + AAC (compatible con reproductores de
  Windows, TVs y editores). Si la calidad elegida no tiene H.264 (1440/2160 en
  YouTube), se usa el mejor video disponible (VP9/AV1) con audio AAC.
- **Audio**: `bestaudio` convertido con FFmpeg a MP3, M4A, OPUS o WAV y bitrate
  128/192/320 kbps (WAV ignora el bitrate).
- **Solo subtítulos**: descarga únicamente subtítulos/transcripción en
  español e inglés, en SRT, VTT o TXT. Si la plataforma no trae subtítulos y la
  transcripción con Whisper está activada, descarga solo el audio en una
  carpeta temporal y genera la transcripción con los tiempos correspondientes.
  Se pueden incrustar en el video o añadir la miniatura como portada y
  metadatos (FFmpeg).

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

### 2. Colocar FFmpeg para empaquetar

El instalador incluye FFmpeg, pero sus binarios no se guardan en Git. Antes de
generar el ejecutable, descarga la build GPLv3 `essentials` de 64 bits desde
https://www.gyan.dev/ffmpeg/builds/ (para esta versión se usó
`ffmpeg-9.1-essentials_build.zip`), descomprímela y copia `ffmpeg.exe` y
`ffprobe.exe` en la carpeta `bin/` en la raíz del proyecto:

```text
bin/ffmpeg.exe
bin/ffprobe.exe
```

La carpeta `bin/` está ignorada por Git. La build usada y sus enlaces de código
fuente están documentados en `THIRD_PARTY_NOTICES.md`.

### 3. Generar el ejecutable con PyInstaller

```bash
pyinstaller --noconfirm --clean DescargadorVideo.spec
```

El `.spec` genera la carpeta `dist/DescargadorVideo/` con
`DescargadorVideo.exe`, `_internal/yt_dlp`, los recursos de `assets/`,
`config.example.json`, `bin/ffmpeg.exe`, `bin/ffprobe.exe`, `LICENSE`,
`TERMS_OF_USE.txt`, `THIRD_PARTY_NOTICES.md` y `licenses/`. El ejecutable no necesita Python
instalado ni FFmpeg instalado en el sistema.

`dist/` y `build/` están ignorados por Git y se regeneran con el comando
anterior. No publiques esas carpetas en el repositorio.

### 4. Generar el instalador con Inno Setup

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
`dist/DescargadorVideo/` (incluidos `bin/ffmpeg.exe`, `bin/ffprobe.exe` y los
avisos legales), crea los accesos directos, incluye el desinstalador y no borra
los datos del usuario. Si cambias código, recursos o el `.spec`, vuelve a
generar `dist/` antes de recompilar el instalador.

## Uso responsable y responsabilidad del usuario

Esta aplicación es una herramienta técnica para descargar contenido al que
tengas derecho de acceso. **Tú eres el único responsable** del uso que hagas de
ella y del contenido que descargues, guardes o compartas: debes respetar los
derechos de autor, los términos de servicio de cada plataforma y la legislación
de tu país. La aplicación no aloja contenido, no concede derechos sobre él y no
está afiliada a las plataformas de origen.

Al instalar o usar la aplicación aceptas las
[Condiciones de uso y descargo de responsabilidad](TERMS_OF_USE.md), que
incluyen la exención de garantías, la limitación de responsabilidad y la
indemnización frente a reclamaciones de terceros. El instalador muestra y exige
aceptar `TERMS_OF_USE.txt` (versión en texto plano del mismo documento), y en el
primer arranque la aplicación muestra las condiciones y solo continúa si pulsas
**Acepto las condiciones**; la aceptación se guarda en `config.json`
(`terminos_aceptados`). Si rechazas, la aplicación se cierra.

## Licencias

- **Condiciones de uso:** `TERMS_OF_USE.md` (responsabilidad del usuario,
  descargo de garantías y limitación de responsabilidad).
- **Código propio de Descargador de video:** licencia **MIT**. Consulta
  `LICENSE`.
- **FFmpeg (incluido):** FFmpeg 9.1, build `9.1-essentials_build-www.gyan.dev`
  con `--enable-gpl --enable-version3`, se distribuye bajo **GPLv3** en
  `bin/ffmpeg.exe` y `bin/ffprobe.exe`, sin modificaciones. Se incluyen
  `licenses/GPL-3.0.txt`, `licenses/FFmpeg-README.txt` y
  `THIRD_PARTY_NOTICES.md` con la versión, el origen de la build y los enlaces
  al código fuente correspondiente y a los scripts de compilación. La licencia
  MIT del proyecto no sustituye las obligaciones de la GPLv3 de FFmpeg.
- **yt-dlp:** licencia **Unlicense** (dedicación al dominio público). Texto en
  `licenses/yt-dlp-UNLICENSE.txt`; proyecto
  [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp).
- **faster-whisper 1.2.1, CTranslate2 4.9.x, av 18 y modelos Whisper de
  Systran:** transcripción local. faster-whisper y CTranslate2 usan licencia
  MIT; av usa licencia BSD-3-Clause; los modelos Whisper se publican bajo
  licencia MIT. Los modelos no se incluyen en el instalador: se descargan en
  la caché de HuggingFace del usuario la primera vez que se usan.
- **Python, Tkinter y las dependencias empaquetadas:** cada componente mantiene
  su propia licencia. El ejecutable de PyInstaller incluye el intérprete de
  Python y las bibliotecas de yt-dlp y faster-whisper instaladas en el entorno
  de compilación.
