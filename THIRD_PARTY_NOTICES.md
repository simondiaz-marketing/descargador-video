# Avisos de componentes de terceros

Este proyecto incluye componentes de terceros con sus propias licencias. La
licencia MIT de este proyecto se aplica únicamente al código propio y no
sustituye las licencias de los componentes listados aquí.

## FFmpeg (incluido en el instalador)

- **Componente:** FFmpeg y FFprobe.
- **Versión:** `9.1-essentials_build-www.gyan.dev` (build estática de 64 bits).
- **Origen de la build:** https://www.gyan.dev/ffmpeg/builds/
- **Archivos incluidos:** `bin/ffmpeg.exe` y `bin/ffprobe.exe`, distribuidos sin
  modificaciones.
- **Licencia:** GNU General Public License, versión 3 (GPLv3), porque la build
  se compiló con `--enable-gpl --enable-version3`.
- **Texto completo de la licencia:** `licenses/GPL-3.0.txt`.
- **Información de compilación y bibliotecas:** `licenses/FFmpeg-README.txt`.
- **Código fuente correspondiente de FFmpeg:**
  https://github.com/FFmpeg/FFmpeg/commit/74e4393595
- **Scripts de compilación de la build de gyan.dev:**
  https://github.com/GyanD/codexffmpeg

Los binarios de FFmpeg se ejecutan como programas separados invocados por la
aplicación. El código fuente correspondiente y los scripts de compilación están
disponibles en los enlaces anteriores. Para solicitar una copia del código
fuente correspondiente, abre un issue en el repositorio del proyecto.

## yt-dlp

- **Versión incluida:** `2026.12.12`.
- **Licencia:** Unlicense (dedicación al dominio público).
- **Texto completo:** `licenses/yt-dlp-UNLICENSE.txt`.
- **Proyecto:** https://github.com/yt-dlp/yt-dlp

## faster-whisper / CTranslate2 / av (transcripción local)

- **faster-whisper 1.2.1:** licencia MIT.
  https://github.com/SYSTRAN/faster-whisper
- **CTranslate2 4.9.x:** licencia MIT.
  https://github.com/OpenNMT/CTranslate2
- **PyAV (`av`) 18.0.0:** licencia BSD-3-Clause.
  https://github.com/PyAV-Org/PyAV
- **Modelos Whisper (`tiny`, `base`, `small`, `medium`, `large-v3`):** licencia
  MIT; se descargan bajo demanda en la caché de HuggingFace del usuario.

## Python, Tkinter y otras dependencias

El ejecutable empaquetado con PyInstaller incluye el intérprete de Python, las
bibliotecas estándar, Tkinter/Tcl/Tk y las dependencias de yt-dlp instaladas
durante la compilación. Cada una mantiene su propia licencia y sus avisos de
copyright.
