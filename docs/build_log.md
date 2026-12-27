# Registro de construcción — Descargador de video

Registro para retomar el trabajo si la sesión se interrumpe. Se avanza por fases y cada una requiere confirmación antes de pasar a la siguiente.

## Fase 0 — Verificación del entorno

- **Fecha:** 2026-12-21
- **Shell:** Git Bash (`/usr/bin/bash`)
- **Directorio de trabajo:** raíz del proyecto
- **Entorno virtual:** `.venv` activado (`source .venv/Scripts/activate`)

### Resultados

| Elemento | Estado | Versión / detalle |
|---|---|---|
| Python | OK con observación | 3.14.11. Es la versión del entorno virtual y coincide con el empaquetado existente (`dist/DescargadorVideo/_internal/python314.dll`). Queda fuera del rango recomendado 3.12 o 3.13. |
| Tkinter | OK | TkVersion 9.0 |
| yt-dlp | OK | 2026.12.12 |
| PyInstaller | OK | 6.22.3 |
| Inno Setup | Falta | No existe `ISCC.exe` en `C:/Program Files (x86)/Inno Setup 6/`, ni en `C:/Program Files/Inno Setup 6/`, ni en `PATH`. |
| Gitleaks | OK | 8.30.1 |
| FFmpeg | OK en `PATH`, ausente en el proyecto | No hay `ffmpeg.exe` en la carpeta del proyecto. En `PATH` hay una build `win64-gpl` instalada vía WinGet (N-129398-gbfce5ca571-20261129). |
| Dependencias | OK | `requirements.txt` solo contiene `yt-dlp==2026.12.12`. `requirements-build.txt` contiene `pyinstaller==6.22.3` y `requirements-dev.txt` contiene `pytest==9.2.0`. No aparecen paquetes de transcripción en los requisitos ni en el entorno virtual. |

### Observaciones

- No se instaló ni desinstaló ningún paquete o herramienta.
- Inno Setup debe instalarse manualmente desde `https://jrsoftware.org/isdl.php` si se confirma continuar; no se instaló.
- La build de FFmpeg detectada en `PATH` es GPL (`win64-gpl`). Se anotará para los avisos de licencia del README y de terceros.
- `git status --short` muestra tres archivos sin seguimiento: `DescargadorVideo.exe.lnk`, `nul` y `ui-ref.png`. No se tocaron.
- No se leyeron ni modificaron `config.json`, `historial.json` ni la carpeta `downloads/`.

### Decisión pendiente

- Confirmar si se continúa con Python 3.14.11 (el usado para el empaquetado actual) o si se reconstruye con Python 3.12/3.13.
- Confirmar la instalación de Inno Setup 6 para poder compilar el instalador en la Fase 4.
- Confirmar el avance a la Fase 1.

## Fase 1 — Verificar el empaquetado base

- **Fecha:** 2026-12-21
- **Confirmación recibida:** continuar con Python 3.14.11 e instalar Inno Setup 6 en la Fase 4.
- **Estado:** verificado; pendiente de confirmación para avanzar a la Fase 2.

### Comprobaciones

| Comprobación | Resultado |
|---|---|
| `dist/DescargadorVideo/DescargadorVideo.exe` | Existe. Tamaño: 11.098.203 bytes. |
| `dist/DescargadorVideo/_internal/yt_dlp` | Existe. |
| `dist/DescargadorVideo/_internal/tcl8.6` | No existe. |
| `dist/DescargadorVideo/_internal/tk8.6` | No existe. |
| `dist/DescargadorVideo/_internal/tcl90.dll` y `tcl9tk90.dll` | Existen. Tcl/Tk 9.0 con las librerías de scripts incrustadas en las DLL (PyInstaller informa `//zipfs:/lib/tcl/tcl_library` y `//zipfs:/lib/tk/tk_library`, sin archivos de datos separados). |
| Tamaño de `dist/DescargadorVideo/` | 49 MB según `du -sm`; 48.068.906 bytes (45,84 MiB) sumando los archivos. |
| Apertura de la ventana | Verificada en una copia temporal aislada: se detectó la ventana visible `Descargador de video 0.1.0`. |

### Observaciones

- La ausencia de `tcl8.6` y `tk8.6` es esperable con Python 3.14.11 y Tk 9.0: esas carpetas corresponden a Tcl/Tk 8.6 (Python 3.12/3.13). En esta compilación las librerías de Tcl/Tk están incrustadas en `tcl90.dll` y `tcl9tk90.dll`. La ventana abre correctamente, por lo que el empaquetado se considera funcionalmente completo.
- La prueba de apertura se hizo sobre una copia en la carpeta temporal aprobada, no sobre `dist/DescargadorVideo/` directamente. La app creó `downloads/` solo dentro de la copia temporal; después se cerró y se eliminó la copia.
- No se modificaron `config.json`, `historial.json`, `downloads/` del proyecto ni el contenido de `dist/`. No se reconstruyó ni se cambió el `.spec`.

### Decisión pendiente

- Confirmar el avance a la Fase 2 aceptando la equivalencia de Tcl/Tk 9.0 incrustado o indicar si se prefiere reconstruir con Python 3.12/3.13 para tener `tcl8.6` y `tk8.6` como carpetas separadas.

## Fase 2 — FFmpeg y ruta de búsqueda

- **Fecha:** 2026-12-21
- **Confirmación recibida:** aceptar Tcl/Tk 9.0 incrustado y avanzar a la Fase 2.
- **Estado:** verificado; pendiente de confirmación para avanzar a la Fase 3.

### Comprobaciones

| Comprobación | Resultado |
|---|---|
| `ffmpeg.exe` / `ffprobe.exe` en el proyecto o en `dist/DescargadorVideo/` | No existen. No se descargó ni copió nada. |
| FFmpeg en `PATH` | Sí. Build `win64-gpl` N-129398-gbfce5ca571-20261129, instalada vía WinGet (`yt-dlp.FFmpeg`). `ffprobe` también está en `PATH`. |
| Licencia de la build detectada | **GPLv3** (`--enable-gpl --enable-version3`), no LGPL. |
| Búsqueda local en `app/downloader.py` | `config.BASE_DIR` apunta a la carpeta del ejecutable cuando la app está empaquetada. `ruta_ffmpeg_local()` busca primero `BASE_DIR/ffmpeg.exe` y luego `BASE_DIR/bin/ffmpeg.exe`. |
| Búsqueda en `PATH` | `ffmpeg_disponible()` comprueba la copia local o `shutil.which("ffmpeg")`. Si hay copia local, `descargar()` fija `ffmpeg_location` a esa ruta. |
| Orden efectivo | 1) junto al ejecutable, 2) subcarpeta `bin/` junto al ejecutable, 3) `PATH`. Cumple lo solicitado; no se propone cambio de código. |
| Pruebas específicas | `python -m pytest -q tests/test_downloader.py -k "ffmpeg" -p no:cacheprovider`: 7 pruebas superadas. |

### Observaciones

- La build detectada es GPLv3. Si en el futuro se distribuye junto al instalador, habrá que cumplir la GPLv3 (incluir avisos y licencia, y ofrecer el código fuente correspondiente). Mientras no se empaquete, FFmpeg sigue siendo una dependencia externa del usuario.
- El README actual indica «PATH y junto al ejecutable» como orden; el código busca primero junto al ejecutable. Se corregirá en la Fase 6.

### Decisión pendiente

- Confirmar si FFmpeg se mantiene como dependencia externa en `PATH` (situación actual) o si se incorpora `ffmpeg.exe`/`ffprobe.exe` junto al ejecutable. En ese segundo caso, indicar la ruta de la build autorizada; no se copiará ni descargará ninguna sin aprobación.
- Confirmar el avance a la Fase 3.

### Decisión tomada (2026-12-21)

- Se mantiene **FFmpeg como dependencia externa en `PATH`**. No se empaqueta ni se descarga.
- Motivo: evita sumar una build GPLv3 de terceros al instalador y sus obligaciones de distribución, mantiene pequeño el instalador y la app ya muestra un error claro si FFmpeg falta. El README de la Fase 6 lo documentará como requisito.

## Fase 3 — Rutas de datos del usuario

- **Fecha:** 2026-12-21
- **Estado:** implementado y verificado. Aprobado por el usuario el 2026-12-21.

### Situación actual

| Dato | Ruta actual | Problema si se instala en `Program Files` |
|---|---|---|
| Configuración | `BASE_DIR/config.json` (`config.SETTINGS_FILE`) | `BASE_DIR` es la carpeta del ejecutable cuando está empaquetado; quedaría dentro de `Program Files`, sin escritura garantizada y se perdería al desinstalar. |
| Historial | `BASE_DIR/historial.json` (`historial.HISTORIAL_FILE`) | Mismo problema. |
| Registro de errores | `BASE_DIR/errores.log` (`config.ERROR_LOG`) | Mismo problema. |
| Descargas por defecto | `BASE_DIR/downloads` (`config.DOWNLOAD_DIR`) | Mismo problema; además la carpeta de descargas quedaría oculta en la instalación. |

- En el proyecto existe `config.json` en la raíz (solo lectura) con una ruta `download_dir` absoluta del equipo; no se reproduce aquí y no se modificó. `historial.json` y `errores.log` no existen en la raíz. Tampoco existen `config.json`, `historial.json`, `errores.log` ni `downloads/` dentro de `dist/DescargadorVideo/`.
- `BASE_DIR` debe seguir siendo la carpeta del ejecutable porque se usa para recursos y para buscar FFmpeg local.

### Propuesta de cambio mínimo

1. En `app/config.py`, añadir `USER_DATA_DIR` resuelto desde `%APPDATA%`:
   - `Path(os.environ["APPDATA"]) / "DescargadorVideo"`.
   - Si `APPDATA` no está definido, usar `Path.home() / "AppData" / "Roaming" / "DescargadorVideo"`.
2. Guardar en `USER_DATA_DIR`:
   - `config.json` (`SETTINGS_FILE`).
   - `historial.json` (`HISTORIAL_FILE` en `app/historial.py`, pasando a `config.USER_DATA_DIR / "historial.json"`).
   - `errores.log` (`ERROR_LOG`).
3. Cambiar solo la carpeta de descargas por defecto a `%USERPROFILE%/Downloads/DescargadorVideo` (con `Path.home() / "Downloads" / "DescargadorVideo"`), porque es una ubicación visible para el usuario, escribible sin administrador y no es adecuada para `Roaming`. La ruta elegida por el usuario se seguirá guardando en `config.json`.
4. `ensure_dirs()` creará automáticamente `USER_DATA_DIR` y la carpeta de descargas por defecto si faltan (con `mkdir(parents=True, exist_ok=True)`); el resto de guardados ya crea su carpeta padre y tolera fallos devolviendo `False`.
5. No migrar ni borrar automáticamente el `config.json` de la raíz ni ningún archivo existente: son datos del usuario. La app empaquetada anterior no creó datos en `dist/DescargadorVideo/`, por lo que no hay datos que rescatar de una instalación previa.

### Comportamiento ante archivos ausentes

- `cargar_configuracion()` ya devuelve `DEFAULT_SETTINGS` si `config.json` no existe, está dañado o no es un objeto válido.
- `cargar_historial()` ya devuelve `[]` si `historial.json` no existe o está dañado.
- `registrar_error()` y los guardados ya devuelven `False` sin lanzar si no pueden escribir.
- Verificación ejecutada: `python -m pytest -q tests/test_config.py tests/test_historial.py -p no:cacheprovider` → 19 pruebas superadas.

### Implementación realizada

- `app/config.py`:
  - Añadido `USER_DATA_DIR` (`%APPDATA%\DescargadorVideo`, con alternativa `~/AppData/Roaming/DescargadorVideo`).
  - `SETTINGS_FILE` y `ERROR_LOG` pasan a `USER_DATA_DIR`.
  - `DOWNLOAD_DIR` pasa a `~/Downloads/DescargadorVideo`.
  - `ensure_dirs()` crea `USER_DATA_DIR` y `DOWNLOAD_DIR` y tolera `OSError` para no tumbar el arranque.
  - `BASE_DIR` se mantiene para recursos y búsqueda local de FFmpeg.
- `app/historial.py`: `HISTORIAL_FILE` pasa a `USER_DATA_DIR/historial.json`.
- `tests/test_config.py` y `tests/test_historial.py`: pruebas de las rutas nuevas y de la creación tolerante de carpetas.
- `config.json` de la raíz, `historial.json`, `downloads/` y cualquier otro dato del usuario no se modificaron.

### Verificación

- `python -m pytest -q -p no:cacheprovider` → **135 pruebas superadas**.
- Prueba aislada con `APPDATA` y `USERPROFILE` temporales: se resolvieron las rutas nuevas, los archivos ausentes se toleraron y `ensure_dirs()` creó ambas carpetas.
- Recompilado `dist/DescargadorVideo/` con `pyinstaller --noconfirm --clean DescargadorVideo.spec` (PyInstaller 6.22.3, Python 3.14.11).
- Prueba del ejecutable recompilado en copia temporal: abrió la ventana `Descargador de video 0.1.0`, creó `%APPDATA%\DescargadorVideo` y `%USERPROFILE%\Downloads\DescargadorVideo` dentro del entorno temporal y no creó `config.json`, `historial.json`, `errores.log` ni `downloads/` junto al ejecutable. La copia temporal se eliminó.
- Tamaño de `dist/DescargadorVideo/`: 49 MB según `du -sm`; 48.069.454 bytes (45,84 MiB). Contiene `yt_dlp`, `tcl90.dll`, `tcl9tk90.dll` y `python314.dll`; no contiene FFmpeg ni datos de usuario.

## Fase 4 — Script de Inno Setup

- **Fecha:** 2026-12-21
- **Estado:** completado y verificado (compilado y probado en carpeta aislada).

### Inno Setup

- Instalado **Inno Setup 6.7.4** desde el enlace oficial de `jrsoftware.org` (release de `jrsoftware/issrc`).
- La sesión no tenía privilegios de administrador, así que se instaló en modo por usuario con `/CURRENTUSER`: `%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe`. El idioma `Spanish.isl` está disponible.

### Decisiones del script

- `PrivilegesRequired=lowest`: instalación por usuario sin UAC ni administrador. Con `DefaultDirName={autopf}\DescargadorVideo`, Inno Setup traduce `{autopf}` a `%LOCALAPPDATA%\Programs\DescargadorVideo`.
- Accesos directos en el menú Inicio y en el escritorio (tarea `desktopicon`, marcada por defecto; el usuario puede desmarcarla).
- `[Files]` copia `..\dist\DescargadorVideo\*` con `recursesubdirs` y `createallsubdirs`.
- Desinstalador incluido (`Uninstallable=yes`) y no borra los datos de `%APPDATA%` ni las descargas.
- `Compression=lzma2` y `SolidCompression=yes`.
- Salida: `installer\Output\DescargadorVideo-Setup.exe`.
- Variables editables al inicio del script: `MyAppName`, `MyAppVersion`, `MyAppPublisher` y `MyAppExeName`. El `AppId` es un GUID estable.

### Compilación y prueba

- Compilado con `ISCC.exe installer/DescargadorVideo.iss` (Inno Setup 6.7.4, 23,235 s): **Successful compile**.
- Salida: `installer/Output/DescargadorVideo-Setup.exe`, 23.505.276 bytes (23 MB).
- SHA-256 al compilar: `b7de5047b6dd400d169c728e8dd0adbac7b073a21e51be0652588e8242d09121`.
- Prueba en carpeta temporal aislada con instalación silenciosa (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=<temporal>`):
  - Código de salida del instalador: 0.
  - Instalados `DescargadorVideo.exe`, `unins000.exe` y `_internal/yt_dlp`.
  - Creados los accesos directos en el escritorio y en el menú Inicio (no existían previamente).
  - Sin `config.json`, `historial.json`, `errores.log` ni `downloads/` en la carpeta de instalación.
  - La app instalada abrió la ventana `Descargador de video 0.1.0`; con `APPDATA` y `USERPROFILE` redirigidos a la carpeta temporal creó sus carpetas de datos y descargas ahí.
  - Desinstalación silenciosa: código 0; carpeta de instalación y ambos accesos directos eliminados.
  - Carpeta temporal eliminada. No se tocaron datos reales del usuario.

## Fase 5 — Privacidad, secretos y preparación para publicar

- **Fecha:** 2026-12-21
- **Estado:** auditoría ejecutada; decisiones tomadas y artefactos pendientes de reconstruir en una nueva sesión.

### Cambios realizados

- `.gitignore`:
  - Se ignoran `build/`, `dist/`, `installer/Output/`, `*.exe`, `*.lnk`, `nul`, `ui-ref.png`, `downloads/`, `.env`, `.env.*`, `ffmpeg.exe`, `ffprobe.exe` y los datos locales (`config.json`, `historial.json`, `settings.json`, logs y temporales).
  - Se exceptúa `DescargadorVideo.spec` (`!DescargadorVideo.spec`) para que el `.spec` del proyecto sí se publique.
- `config.example.json`: creado con todos los campos de `DEFAULT_SETTINGS` y `download_dir` vacío (sin rutas personales).
- `app/config.py`: si no existe `config.json`, `cargar_configuracion()` usa `config.example.json` como plantilla antes de caer a los valores por defecto. La ruta sigue siendo `%APPDATA%\DescargadorVideo\config.json`.
- `DescargadorVideo.spec`: incluye `config.example.json` en los datos empaquetados.
- `tests/test_config.py`: pruebas de la plantilla de ejemplo, de ausencia de configuración y de la plantilla empaquetada.
- `python -m pytest -q -p no:cacheprovider` → **135 pruebas superadas**.

### Auditoría de privacidad y secretos

- `git check-ignore` confirmó como ignorados `config.json`, `historial.json`, `installer/Output/DescargadorVideo-Setup.exe`, `build/`, `dist/`, `.venv/`, `.vscode/`, `ui-ref.png`, `nul` y `DescargadorVideo.exe.lnk`.
- Archivos candidatos a publicar (rastreados + sin seguimiento no ignorados): no contienen rutas de usuario, correos ni tokens. `config.example.json` no contiene ruta personal.
- Datos locales que no se publican:
  - `config.json` (ignorado) contiene una ruta absoluta local; no se modificó ni se versionó.
  - `.vscode/tasks.json` (ignorado) contiene una ruta local; no se versionó.
  - `downloads/` contiene videos del usuario (ignorados); no se tocaron.
  - En el historial de Git nunca existieron `config.json`, `historial.json`, `errores.log`, `.env`, videos ni accesos directos.
- Imágenes del proyecto (`assets/icon.ico`, `icon.png`, `check_on.png`, `check_off.png`): sin metadatos de texto ni cadenas de usuario/ruta.
- Gitleaks 8.30.1:
  - Worktree (`gitleaks detect --source . --no-git --redact --verbose`): 17,37 MB escaneados, **sin fugas**.
  - Historial (`gitleaks detect --source . --redact --verbose`): 7 commits escaneados, **sin fugas**.
- `README.md`, `installer/DescargadorVideo.iss` y `DescargadorVideo.spec`: sin correos, rutas personales ni tokens.
- Instalador actual (ignorado): `installer/Output/DescargadorVideo-Setup.exe`, 23.505.276 bytes, SHA-256 `b7de5047b6dd400d169c728e8dd0adbac7b073a21e51be0652588e8242d09121`. Debe subirse como asset de la Release, no dentro del repositorio.

### Hallazgos que requieren decisión

1. **Nombre personal en el código:** `app/ui.py` muestra un nombre personal en el pie de la aplicación (introducido en `acbbd21`). Es el único nombre personal en archivos versionables; no se reproduce aquí. Decidir si se conserva como crédito o se sustituye por un texto neutro.
2. **Metadatos e historial de Git:** los 7 commits usan nombre y correo personales como autor y committer. Además, el historial contiene dos commits con funciones de transcripción (`faster-whisper`/Whisper) y sus dos reversiones, aunque el árbol actual no las tiene. Si se publica el historial tal cual, todo eso queda visible. Para un repositorio público de versión única conviene reescribir el historial a un commit inicial limpio, con identidad neutra o el correo noreply de GitHub. Requiere aprobación explícita por ser una reescritura destructiva. La configuración global de Git también tiene identidad personal; se puede evitar en el commit con `git -c user.name=... -c user.email=...` o cambiando la configuración local del repositorio.
3. **Artefactos desactualizados:** `dist/DescargadorVideo/` y el instalador se compilaron antes de añadir `config.example.json`, la plantilla en `app/config.py` y el cambio del `.spec`. `dist/DescargadorVideo/_internal/config.example.json` no existe todavía. Hay que reconstruir con PyInstaller, recompilar el instalador con Inno Setup, repetir la prueba aislada y recalcular el SHA-256 antes de publicar.

### Decisiones del usuario (2026-12-21)

- **Pie de la aplicación:** conservar el nombre personal como crédito tal como está en `app/ui.py`; no se modifica.
- **Historial de Git:** publicar el proyecto como un único commit inicial limpio, sin el historial anterior ni los commits de transcripción.
- **Reconstrucción:** no se realiza en esta sesión; se difiere a una sesión nueva con un prompt de relevo entregado fuera del repositorio.
- **Identidad del commit público:** pendiente de confirmar en la sesión nueva (identidad neutra o correo noreply de GitHub, no la identidad personal global).

### Pendiente para la sesión de reconstrucción

- Reconstruir `dist/DescargadorVideo/` con PyInstaller y verificar que incluye `_internal/config.example.json`.
- Recompilar el instalador con Inno Setup, con confirmación previa, probarlo en carpeta aislada y recalcular SHA-256.
- Actualizar `README.md` (Fase 6).
- Repetir la auditoría (pruebas, búsqueda de rutas/correos/secretos y Gitleaks en worktree e historial).
- Crear el commit inicial único con la identidad que apruebe el usuario y publicar solo tras confirmación explícita.
- No se hizo commit, push ni configuración de remoto en esta sesión.

## Fase 5 (continuación) — Reconstrucción del ejecutable

- **Fecha:** 2026-12-21
- **Estado:** ejecutable reconstruido y verificado; instalador pendiente de confirmación para recompilar.

### PyInstaller

- Comando: `pyinstaller --noconfirm --clean DescargadorVideo.spec` (PyInstaller 6.22.3, Python 3.14.11). Código de salida: **0**.
- Advertencias esperadas: `curl_cffi` y `yt_dlp_ejs` no son paquetes y se omite su recolección de datos; la compilación termina correctamente.
- `dist/DescargadorVideo/`:
  - 48.070.514 bytes (45,84 MiB) sumando archivos.
  - Contiene `DescargadorVideo.exe`, `_internal/config.example.json`, `_internal/yt_dlp`, `_internal/tcl90.dll`, `_internal/tcl9tk90.dll` y `_internal/python314.dll`.
  - No contiene `config.json`, `historial.json`, `errores.log`, `downloads/`, `ffmpeg.exe` ni `ffprobe.exe`.

### Prueba aislada

- Copia temporal de `dist/DescargadorVideo/` con `APPDATA` y `USERPROFILE` redirigidos a carpetas temporales.
- La ventana `Descargador de video 0.1.0` abrió correctamente.
- Se crearon `%APPDATA%\DescargadorVideo` y `%USERPROFILE%\Downloads\DescargadorVideo` dentro del entorno temporal.
- No se crearon `config.json`, `historial.json`, `errores.log` ni `downloads/` junto al ejecutable.
- Al solo abrir la app no se creó `config.json` en `%APPDATA%` (informativo).
- Plantilla empaquetada: se modificó solo la copia temporal de `_internal/config.example.json` con valores distintivos y, sin `config.json`, `cargar_configuracion()` devolvió `mode=audio`, `video_quality=720`, `subtitulos=False`. Confirma que se usa la plantilla empaquetada como base.
- La carpeta temporal se eliminó; no se tocaron datos reales.

## Fase 6 — Documentación

- **Fecha:** 2026-12-21
- **Estado:** completada y verificada (README actualizado, instalador compilado y probado en carpeta aislada).

### Cambios

- `README.md` reescrito con:
  - Instalación mediante `DescargadorVideo-Setup.exe` desde Releases, instalación por usuario, accesos directos y desinstalación que no borra datos.
  - Aviso de SmartScreen/antivirus y verificación con SHA-256.
  - Rutas de datos en `%APPDATA%\DescargadorVideo` y descargas en `%USERPROFILE%\Downloads\DescargadorVideo`; aclaración de que no se guardan junto al ejecutable.
  - `config.example.json` como plantilla si falta `config.json`.
  - FFmpeg como dependencia externa, orden de búsqueda corregido (junto al ejecutable, `bin/` junto al ejecutable y luego `PATH`) y licencia de la build detectada (GPLv3).
  - Licencia Unlicense de yt-dlp.
  - Compilación con `pyinstaller --noconfirm --clean DescargadorVideo.spec` y con Inno Setup; el instalador se publica como asset de Release.
  - Requisito de Python 3.11 o superior, según `Requires-Python` de yt-dlp 2026.12.12 (probado con 3.14.11).
  - Eliminada la referencia a `ui-ref.png` (archivo local ignorado) y las afirmaciones antiguas sobre datos junto al `.exe` y orden de FFmpeg.
- `requirements-build.txt`: comentario actualizado para usar `DescargadorVideo.spec` en lugar del comando antiguo con `--onefile`.
- El crédito del pie en `app/ui.py` se mantiene sin cambios, según la decisión del usuario.

### Auditoría de la documentación

- `python -m pytest -q -p no:cacheprovider` → **135 pruebas superadas**.
- Búsqueda de rutas de perfil, nombres, correos y tokens en `README.md`, `installer/DescargadorVideo.iss`, `DescargadorVideo.spec`, `config.example.json`, `requirements-build.txt` y `docs/build_log.md`: **sin coincidencias**.
- Gitleaks worktree: 17,38 MB escaneados, **sin fugas**.
- Gitleaks historial actual (7 commits, aún pendiente de reemplazar por el commit único): **sin fugas**.

### Instalador: compilación y prueba

- Compilado tras confirmación explícita con `"$LOCALAPPDATA/Programs/Inno Setup 6/ISCC.exe" installer/DescargadorVideo.iss` (Inno Setup 6.7.4): **Successful compile** (66,453 s), código de salida 0.
- Salida: `installer/Output/DescargadorVideo-Setup.exe`, **23.503.668 bytes (23 MB)**.
- SHA-256: `18f5300c49d2caa92fdae9214006ce1ff17da46ec0ed8d80e7fd0c068ba947e3`.
- Prueba en carpeta temporal aislada con instalación silenciosa (`/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP- /DIR=<temporal> /TASKS=desktopicon`):
  - Código de salida del instalador: 0.
  - Instalados `DescargadorVideo.exe`, `unins000.exe`, `_internal/yt_dlp` y `_internal/config.example.json`.
  - Creados los accesos directos en el escritorio y en el menú Inicio (no existían previamente).
  - Sin `config.json`, `historial.json`, `errores.log` ni `downloads/` en la carpeta de instalación.
  - La app instalada abrió la ventana `Descargador de video 0.1.0`; con `APPDATA` y `USERPROFILE` redirigidos a la carpeta temporal creó sus carpetas de datos y descargas ahí, sin crear datos junto al ejecutable.
  - La plantilla instalada `_internal/config.example.json` se usó correctamente sin `config.json` (probada con valores distintivos en la copia temporal).
  - Desinstalación silenciosa: código 0; carpeta de instalación y ambos accesos directos eliminados.
  - Carpeta temporal eliminada. No se tocaron datos reales del usuario.
- El instalador está ignorado por Git (`installer/Output/` y `*.exe`) y se destina a publicarse como asset de Release.

### Auditoría final pre-commit

- Suite completa: **135 pruebas superadas**.
- Gitleaks worktree: 17,39 MB escaneados, **sin fugas**.
- Gitleaks historial actual (7 commits, pendiente de reemplazar por el commit único): **sin fugas**.
- Búsqueda de rutas de perfil, nombres, correos y tokens en todos los archivos publicables: la única coincidencia es el crédito aprobado en `app/ui.py`; sin otras coincidencias.
- `git check-ignore`: `config.json`, `historial.json`, `downloads/prueba.mp4`, `installer/Output/`, `dist/`, `build/`, `.venv/`, `.vscode/`, `DescargadorVideo.exe.lnk`, `nul` y `ui-ref.png` ignorados. `downloads/.gitkeep`, `config.example.json`, `DescargadorVideo.spec`, `installer/DescargadorVideo.iss`, `README.md` y `docs/build_log.md` son publicables.
- Datos reales del usuario sin modificar: `config.json` y los dos videos de `downloads/` siguen presentes con sus tamaños originales.
- Instalador verificado: 23.503.668 bytes, SHA-256 `18f5300c49d2caa92fdae9214006ce1ff17da46ec0ed8d80e7fd0c068ba947e3`, fuera de Git por `installer/Output/` y `*.exe`.

### Commit inicial único

- Antes de reescribir se guardó una copia de seguridad del historial anterior (7 commits) fuera del repositorio, en la carpeta temporal de trabajo; no forma parte del proyecto publicable.
- Se creó una rama huérfana y se prepararon **29 archivos** publicables. La comprobación del índice no encontró `config.json`, `historial.json`, `downloads/` (salvo `.gitkeep`), `installer/Output/`, `.exe`, `dist/`, `build/`, `.venv/`, `.vscode/`, `ui-ref.png`, `nul` ni accesos directos.
- Se creó el commit inicial único con mensaje `Versión inicial de Descargador de video`, autor y committer `Descargador de video` con el correo noreply de GitHub proporcionado por el usuario (no se reproduce aquí).
- El hook de Gitleaks previo al commit escaneó 17,39 MB y no encontró fugas.
- La rama `main` se reemplazó por este único commit; el historial anterior quedó fuera de las referencias del repositorio. No se configuró remoto ni se hizo push.

### Publicación

- **Fecha:** 2026-12-21.
- Repositorio público creado en GitHub con la rama `main` y el commit inicial único.
- Release `v0.1.0` («Descargador de video 0.1.0») con el asset `DescargadorVideo-Setup.exe` (23.503.668 bytes, SHA-256 `18f5300c49d2caa92fdae9214006ce1ff17da46ec0ed8d80e7fd0c068ba947e3`).
- Sin pendientes.





## Versión 0.2.0 — FFmpeg incluido y licencias

- **Fecha:** 2026-12-21.
- Decisión del usuario: código propio bajo **MIT** y FFmpeg empaquetado bajo **GPLv3**.
- Build de FFmpeg elegida: `9.1-essentials_build-www.gyan.dev` (64 bits, estática, GPLv3, origen https://www.gyan.dev/ffmpeg/builds/).
  - `ffmpeg.exe`: 110.590.976 bytes, SHA-256 `ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07`.
  - `ffprobe.exe`: 110.374.912 bytes, SHA-256 `df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08`.
  - Los binarios se colocan en `bin/` (ignorada por Git) y el `.spec` los copia a `dist/DescargadorVideo/bin/` junto con `LICENSE`, `THIRD_PARTY_NOTICES.md` y `licenses/`.
- Archivos nuevos versionados: `LICENSE` (MIT), `THIRD_PARTY_NOTICES.md`, `licenses/GPL-3.0.txt`, `licenses/FFmpeg-README.txt`, `licenses/yt-dlp-UNLICENSE.txt`.
- Documentación actualizada: README (FFmpeg incluido, orden de búsqueda, compilación, licencias) y versión `0.2.0` en `app/config.py`, `app/__init__.py` e `installer/DescargadorVideo.iss`.
- Suite completa: **138 pruebas superadas**.
- PyInstaller (`pyinstaller --noconfirm --clean DescargadorVideo.spec`): código 0; `dist/DescargadorVideo/` ≈260 MB (incluye `bin/ffmpeg.exe` y `bin/ffprobe.exe` de 106 MB cada uno); sin datos de usuario.
- Inno Setup 6.7.4: código 0; `installer/Output/DescargadorVideo-Setup.exe` de **81.684.527 bytes** (≈77,9 MiB), SHA-256 `95dbc503d1d0b58a197c170dcde3ab7c8c8617aacd39884684dd92cdefb2f6f8`.
- Prueba aislada del instalador en carpeta temporal:
  - Instalación silenciosa código 0; instalados ejecutable, desinstalador, `bin/ffmpeg.exe`, `bin/ffprobe.exe`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `licenses/*`, `_internal/yt_dlp` y `_internal/config.example.json`.
  - `bin/ffmpeg.exe -version` respondió `ffmpeg version 9.1-essentials_build-www.gyan.dev`.
  - La app instalada abrió la ventana `Descargador de video 0.2.0` con `APPDATA`, `USERPROFILE` y `LOCALAPPDATA` redirigidos; creó datos solo en las carpetas temporales y nada junto al ejecutable.
  - Desinstalación silenciosa código 0; carpeta temporal eliminada; datos reales del usuario intactos.

## Versión 0.2.1 — Subtítulos desactivados por defecto y aviso de fallo

- **Fecha:** 2026-12-21.
- Subtítulos desactivados por defecto en `app/config.py` y `config.example.json`; los `config.json` existentes conservan su preferencia.
- Si los subtítulos están activados y fallan (por ejemplo, error 429 de YouTube), `app/downloader.py` lanza `SubtitulosNoDisponibles` y la interfaz muestra un diálogo modal **«Subtítulos no disponibles»**:
  - Aceptar: **Descargar solo el video** (o **Descargar solo el audio** en modo audio); reintenta sin subtítulos ni incrustación.
  - Rechazar: **Cancelar descarga**.
  - En modo solo subtítulos no se ofrece alternativa; se muestra el error normal.
- README actualizado con el comportamiento de subtítulos y la sección **Actualizar desde una versión anterior**.
- Suite completa: **145 pruebas superadas**. Prueba automática del diálogo: aceptar video, aceptar audio y rechazar.
- Compilación local de prueba (sin publicar en ese momento): PyInstaller código 0; Inno Setup 6.7.4 código 0; `installer/Output/DescargadorVideo-Setup.exe` de **81.676.657 bytes**, SHA-256 `74c1ede7dd0d132d66502b4be2174c867ca60b6c3412ce26b0bc6b9a3b38bf99`.
- Prueba aislada del instalador: instalación silenciosa código 0; plantilla con `"subtitulos": false`; `bin/ffmpeg.exe` presente; ventana `Descargador de video 0.2.1`; desinstalación código 0; carpeta temporal eliminada; datos reales intactos.
- Publicación: commit en `main`, push a `origin` y Release `v0.2.1` con el instalador adjunto y las instrucciones de actualización.

## Rama de prueba — Comprobación de actualizaciones

- **Fecha:** 2026-12-21.
- **Rama:** `prueba/actualizaciones` (creada desde `main`; sin push ni merge).
- **Objetivo:** que quienes ya descargaron e instalaron la app reciban un aviso cuando se publique una versión nueva, sin dejar de funcionar si no hay Internet.

### Implementación

- `app/actualizaciones.py`:
  - Consulta `https://api.github.com/repos/simondiaz-marketing/descargador-video/releases/latest` por HTTPS (solo salida, sin sockets de escucha).
  - Compara versiones numéricas (`v0.3.0 > 0.2.1`) y extrae la página de la Release, las notas y el enlace del asset `DescargadorVideo-Setup.exe` si existe.
  - Devuelve un resultado controlado (`disponible`, `actualizada` o `error`) ante falta de red, límite de peticiones, HTTP 404 u otros errores.
- La consulta se identifica con el `User-Agent` genérico `DescargadorVideo`, sin la versión instalada ni datos del equipo.
- No guarda ningún archivo de estado: la comprobación ocurre en cada arranque (si está activada).
- `app/config.py` y `config.example.json`: nuevo ajuste booleano `buscar_actualizaciones`, activado por defecto.
- `app/ui.py`:
  - Comprobación automática al iniciar (tras 1,5 s) en un hilo aparte; el resultado llega por la cola existente.
  - Menú **⋮**: versión instalada, **Buscar actualizaciones…** y casilla **Avisar de versiones nuevas al iniciar**.
  - Si hay versión nueva muestra las novedades y, solo si el usuario acepta, abre la página de la Release en el navegador. No descarga ni ejecuta el instalador automáticamente.
- `installer/DescargadorVideo.iss`: `CloseApplications=yes` y `RestartApplications=yes` para cerrar la app abierta durante una actualización y reabrirla al terminar.
- `README.md`: sección de actualización, privacidad de la consulta y qué ve GitHub.
- `tests/test_actualizaciones.py`: comparación de versiones, lectura de la Release, errores sin red/HTTP/JSON, desactivación de aviso y diálogo de la interfaz con dobles de prueba.

### Verificación

- `python -m pytest -q -p no:cacheprovider`: **159 pruebas superadas** (sin red real).
- Sin compilar ni publicar en esta rama. Antes de llevarlo a `main`: subir `APP_VERSION` (y `MyAppVersion`), reconstruir `dist/` y el instalador, publicar la Release con `DescargadorVideo-Setup.exe` y su SHA-256, y documentar si se quiere además actualización desatendida del instalador.

## Versión 0.3.0 — Videos largos: progreso/cancelación de FFmpeg y espacio en disco

- **Fecha:** 2026-12-23.
- **Rama:** `prueba/actualizaciones` (cambios locales; sin push ni Release todavía).
- `app/downloader.py`:
  - Instrumentación del `Popen` de los posprocesadores de yt-dlp para añadir `-progress pipe:1 -nostats` a FFmpeg y leer el avance real (porcentaje, tiempo procesado, velocidad y ETA). Si yt-dlp cambia su estructura interna, se continúa sin instrumentación.
  - Cancelación durante el posprocesado: si el evento de cancelación se activa, se mata FFmpeg, se elimina la salida parcial y se lanza `DescargaCancelada`.
  - Nuevos estados `status="postprocessing"` con `fase` `inicio`/`progreso`/`fin` enviados por `al_progreso`.
  - `EspacioInsuficiente` (subclase de `ErrorDescarga`): vigilancia del disco durante la descarga (máx. una consulta por segundo) y comprobación antes de unir video y audio con FFmpeg.
  - Estimación de tamaño: `estimar_tamanos` (por calidad de video y audio desde los formatos de yt-dlp) y `estimar_tamano_descarga` (video, audio MP3/M4A/OPUS/WAV y recorte). `obtener_info` devuelve la clave `tamanos`.
- `app/ui.py`:
  - La barra y el estado muestran el posprocesado de FFmpeg en español (`etiqueta_postprocesador`) con porcentaje, tiempo, velocidad y tiempo restante.
  - El evento `finished` de cada pista ya no pone la barra al 100 % antes de tiempo.
  - Antes de descargar se compara el tamaño estimado (×2 por el espacio temporal de FFmpeg) con el espacio libre y se pide confirmación si no alcanza; se mantiene el aviso de < 200 MB cuando no hay estimación.
- `README.md`: documentados el progreso/cancelación del posprocesado y la comprobación de espacio; versión actual `0.3.0`.
- Versión `0.3.0` en `app/config.py`, `app/__init__.py`, `installer/DescargadorVideo.iss` y `README.md`.
- Pruebas: `tests/test_posprocesado.py` (nuevo) y ajuste de `tests/test_downloader.py` para la clave `tamanos`.
- `python -m pytest -q -p no:cacheprovider`: **180 pruebas superadas** (sin red real).
- Verificación con FFmpeg real: unión con `FFmpegMergerPP` de yt-dlp con eventos `inicio → progreso → fin`; cancelación a mitad mata el proceso y borra la salida parcial.
- PyInstaller (`pyinstaller --noconfirm --clean DescargadorVideo.spec`): código 0; `dist/DescargadorVideo/DescargadorVideo.exe` de **11.126.872 bytes**, SHA-256 `ea7f3f1b37950e0c5ac83d6e38717053d5a74e827c4ff85900c13a71bbcfe082`; incluye `bin/ffmpeg.exe`, `bin/ffprobe.exe`, `licenses/`, `LICENSE` y `THIRD_PARTY_NOTICES.md`.
- Inno Setup 6: código 0; `installer/Output/DescargadorVideo-Setup.exe` de **81.704.421 bytes**, versión `0.3.0.0`, SHA-256 `b34ddfab9add8e8fa214cd934cbb2293bddc974b4773bc713d49f5273be9afbb`.
- Prueba aislada del instalador: instalación silenciosa código 0 en carpeta temporal; ventana `Descargador de video 0.3.0` con `APPDATA`, `USERPROFILE` y `LOCALAPPDATA` redirigidos; desinstalación silenciosa código 0; carpeta temporal eliminada; datos reales intactos.
- **Pendiente:** publicar la Release en GitHub con el instalador y su SHA-256 cuando el usuario lo indique.

## Versión 0.3.0 — Integración de Whisper, aviso de actualizaciones, progreso/cancelación y espacio

- **Fecha:** 2026-12-26.
- Se fusionó `prueba/actualizaciones` en `main` (commit de fusión `3be88f4`), resolviendo conflictos en `app/config.py`, `app/downloader.py`, `app/ui.py` y `config.example.json` para conservar ambas líneas de trabajo:
  - Transcripción local con Whisper y términos de uso (de `main`).
  - Aviso de nuevas versiones desde GitHub Releases, progreso/cancelación del posprocesado de FFmpeg, vigilancia de espacio y estimación de tamaño (de `prueba/actualizaciones`).
- `installer/DescargadorVideo.iss`:
  - Versión `0.3.0`, coincidente con `app/config.py`, `app/__init__.py` y `README.md`.
  - Corregido el error de compilación: eliminado `flags: default` inválido del componente `whisper` (queda opcional y marcado por defecto).
  - La limpieza de las bibliotecas de IA cuando no se selecciona `whisper` se movió de `[InstallDelete]` (que se ejecuta antes de copiar archivos) a `CurStepChanged(ssPostInstall)` con `DelTree`.
  - Aviso de Inno Setup resuelto usando `WizardIsComponentSelected`.
- Pruebas: **188 pruebas superadas** (`python -m pytest -q -p no:cacheprovider`, sin red real).
- PyInstaller (`pyinstaller --noconfirm --clean DescargadorVideo.spec`): código 0; `dist/DescargadorVideo/` de **511 MB** con `DescargadorVideo.exe`, `bin/ffmpeg.exe`, `bin/ffprobe.exe`, recursos legales y bibliotecas de Whisper (`faster_whisper`, `ctranslate2`, `av`, `tokenizers`, `huggingface_hub`, `hf_xet`, `onnxruntime`).
- Inno Setup 6.7.4: código 0 sin avisos; `installer/Output/DescargadorVideo-Setup.exe` de **148.460.683 bytes** (≈141,6 MiB), SHA-256 `215c1e745d755c6ee082b4b28972fd0b03d754b3e2056c5cac1ec8aa1642a485`.
- Prueba aislada (carpeta temporal `opencode/prueba-instalador-030`, entorno de usuario redirigido):
  - Instalación silenciosa con `whisper` (por defecto): código 0; instalados ejecutable, desinstalador, `bin/ffmpeg.exe` (9.1), `bin/ffprobe.exe`, `TERMS_OF_USE.txt`, `licenses/GPL-3.0.txt` y `_internal/faster_whisper`.
  - Arranque de la app instalada con `APPDATA`, `USERPROFILE` y `LOCALAPPDATA` redirigidos: ventana `Descargador de video 0.3.0`; no se crearon datos de usuario en la carpeta de instalación.
  - Desinstalación silenciosa: código 0; carpeta de instalación eliminada; datos temporales de usuario intactos.
  - Instalación silenciosa sin componente Whisper (`/COMPONENTS=""`): código 0; ejecutable y FFmpeg presentes; eliminadas `faster_whisper`, `ctranslate2`, `av.libs`, `onnxruntime`, `tokenizers` y `hf_xet`; desinstalación código 0.
- **Pendiente:** push a `origin` y publicación de la Release `v0.3.0` con el instalador y su SHA-256, a la espera de confirmación del usuario.

## Versión 0.3.0 — Logo nuevo y VLC como reproductor preferido

- **Fecha:** 2026-12-26.
- **Logo/icono:** sustituidos `assets/icon.png` (256×256) y `assets/icon.ico` (7 tamaños: 16, 24, 32, 48, 64, 128 y 256 px) a partir de la imagen RGBA 1024×1024 proporcionada por el usuario, recortada al contenido y redimensionada con LANCZOS. El `.spec` y el instalador ya usan `icon.ico`, por lo que el icono se actualiza en la ventana, el ejecutable y el instalador.
- **Reproducción con VLC:** `app/ui.py`
  - `buscar_vlc()` detecta `vlc.exe` en `Program Files`, `Program Files (x86)`, `%LOCALAPPDATA%\Programs`, el `PATH` y el registro de Windows (`App Paths`).
  - `abrir_archivo()` abre los archivos de audio/video con VLC si está instalado; si no, o si son carpetas/subtítulos, usa el reproductor predeterminado del sistema.
  - El menú **⋮** muestra «Reproductor: VLC Media Player (recomendado)» si está detectado o «Instalar VLC (reproductor recomendado)…» si falta.
  - `README.md`: nueva sección **Reproducción de los videos descargados** con la recomendación de VLC (VP9/AV1, Opus, MKV) y el comportamiento de detección.
  - Pruebas añadidas en `tests/test_acciones.py` (VLC preferido, fallback, archivos no multimedia, detección de ruta). Suite completa: **191 pruebas superadas**.
- **Recompilación:** la app en ejecución desde `dist\DescargadorVideo` bloqueaba archivos de `dist/`; se compiló en `dist_nuevo/` sin interrumpirla (`pyinstaller --noconfirm --clean --distpath dist_nuevo --workpath build_nuevo DescargadorVideo.spec`, código 0) y se añadió `#define MyDistDir` al `.iss` para apuntar a esa carpeta. Carpetas temporales `dist_nuevo/` y `build_nuevo/` eliminadas después.
- Inno Setup 6.7.4: código 0; `installer/Output/DescargadorVideo-Setup.exe` de **148.448.337 bytes**, SHA-256 `2eb6ddb0d7ea21ddda93f0d4d9dbfd28bf497ac515a753051852b99775bdc5c9`.
- Prueba aislada repetida con el instalador final: instalación con Whisper código 0 (ejecutable, desinstalador, FFmpeg 9.1, FFprobe, términos, licencias y `faster_whisper` presentes); ventana `Descargador de video 0.3.0` con entorno redirigido y sin datos en la carpeta de instalación; desinstalación código 0; instalación sin Whisper código 0 con bibliotecas de IA eliminadas; temporal eliminada.
- **Pendiente:** push a `origin` y publicación de la Release `v0.3.0` con el instalador y su SHA-256, a la espera de confirmación del usuario.

## Versión 0.3.0 — Correcciones de opciones avanzadas y recompilación

- **Fecha:** 2026-12-26.
- **Correcciones verificadas con descargas reales:**
  - `app/downloader.py`: con la casilla «Descargar la lista de reproducción completa» desmarcada (`noplaylist=True`) se añade `playlist_items="1"`, porque yt-dlp ignora `noplaylist` en URLs `playlist?list=…` y descargaba la lista entera. Ahora descarga solo el primer video.
  - `app/downloader.py`: `_clasificar_error` distingue «FFmpeg no instalado» de «FFmpeg falló al procesar» (`ffmpeg exited with code…`), que antes se reportaba como falta de FFmpeg (p. ej. recorte que empieza después del final del video).
  - `app/ui.py`: si se conoce la duración, avisa antes de descargar cuando el inicio del recorte es igual o posterior al final del video.
  - `tests/test_downloader.py`: pruebas nuevas para `playlist_items` y la clasificación del error de FFmpeg. Suite completa: **193 pruebas superadas**.
- PyInstaller (`pyinstaller --noconfirm --clean DescargadorVideo.spec`): código 0; `dist/DescargadorVideo/` ≈511 MB; `DescargadorVideo.exe` de **20.619.836 bytes**; incluye `bin/ffmpeg.exe` y `bin/ffprobe.exe` 9.1, `licenses/`, `TERMS_OF_USE.txt` y bibliotecas de Whisper.
- Inno Setup 6.7.4: código 0; `installer/Output/DescargadorVideo-Setup.exe` de **148.441.777 bytes** (≈141,6 MiB), SHA-256 `5cf5ca54e52626f75579987a8a8d01515d9a4a490e4a52b0cab24a0ee727fd5f`.
- Prueba aislada (carpeta temporal `opencode/prueba-instalador-avanzadas`, entorno de usuario redirigido):
  - Instalación silenciosa con Whisper por defecto: código 0; presentes ejecutable, desinstalador, `bin/ffmpeg.exe` (9.1), `bin/ffprobe.exe` (9.1), `TERMS_OF_USE.txt`, `licenses/` y `_internal/faster_whisper`.
  - Arranque de la app instalada: proceso activo y ventana visible «Condiciones de uso» (perfil nuevo); carpeta `roaming\DescargadorVideo` creada solo en el entorno temporal; ningún dato en la carpeta de instalación.
  - Comprobado que el ejecutable instalado contiene el código nuevo (`playlist_items`, `ffmpeg exited with code`, aviso de recorte en `app.ui`).
  - Desinstalación silenciosa: código 0; carpeta de instalación eliminada; carpeta temporal borrada; datos reales del usuario intactos; sin accesos directos.
- **Pendiente:** confirmar con el usuario commit/push y publicación de la Release con el instalador y su SHA-256.

## Versión 0.3.0 — Miniatura guardada como PNG

- **Fecha:** 2026-12-26.
- **Problema:** en TikTok la URL de la miniatura acaba en `.image`; yt-dlp guardaba el archivo con extensión `.image` (aunque su contenido era JPEG).
- **Cambios:**
  - `app/downloader.py`: con «Guardar miniatura como imagen» se añade el posprocesador `FFmpegThumbnailsConvertor` (`format: "png"`, `when: "before_dl"`) antes de incrustar la portada; la miniatura se guarda siempre como `.png` real y se elimina el archivo original.
  - `app/ui.py`: etiqueta actualizada a «Guardar miniatura como imagen (PNG)».
  - `tests/test_downloader.py`: pruebas del posprocesador y de su orden respecto a `EmbedThumbnail`. Suite: **193 pruebas superadas**.
- **Verificación real:** TikTok (`7714486859530800385`) y YouTube (`jNQXAC9IVRw`) con miniatura sola y con portada+miniatura guardan `… [id].png` con cabecera PNG (`89504e470d0a1a0a`); en el MP4 de TikTok la portada incrustada es un stream `png` con `attached_pic=1`.
- **Recompilación:** PyInstaller código 0 (`DescargadorVideo.exe` 20.619.897 bytes); Inno Setup 6.7.4 código 0; `installer/Output/DescargadorVideo-Setup.exe` de **148.435.461 bytes**, SHA-256 `80c423408d358e0073af46b79e21ecc04e5e62f253fe89244e9d538c0a2ffcfc`.
- **Prueba aislada:** instalación silenciosa código 0 (FFmpeg/FFprobe 9.1 y Whisper presentes); el ejecutable instalado contiene `FFmpegThumbnailsConvertor` y la etiqueta PNG; ventana visible «Condiciones de uso» con perfil redirigido; desinstalación silenciosa código 0; temporales eliminados; datos reales intactos.

## Versión 0.3.1 — Opciones avanzadas corregidas, miniatura PNG y publicación

- **Fecha:** 2026-12-27.
- **Versión:** `0.3.1` en `app/config.py`, `app/__init__.py`, `installer/DescargadorVideo.iss` y `README.md`.
- **Cambios incluidos:**
  - Playlist desmarcada (`noplaylist=True`) limitada a 1 elemento con `playlist_items="1"` también en URLs `playlist?list=…`.
  - Error de posprocesado de FFmpeg diferenciado de «FFmpeg no instalado»; aviso en la interfaz si el inicio del recorte es igual o posterior al final del video.
  - Miniatura guardada siempre como PNG real mediante `FFmpegThumbnailsConvertor` (caso TikTok `.image`); etiqueta «Guardar miniatura como imagen (PNG)».
  - `README.md` actualizado: opciones avanzadas, formatos de miniatura, playlist, recorte y errores de FFmpeg.
  - `interfaz.png` actualizada por el usuario con la captura de la interfaz actual.
- **Pruebas:** 193 pruebas superadas; gitleaks sin hallazgos.
- **Compilación:** PyInstaller código 0 (`DescargadorVideo.exe` 20.619.897 bytes); Inno Setup 6.7.4 código 0 (compilado en carpeta temporal por bloqueos del antivirus sobre la carpeta de salida y copiado a `installer/Output/`); `installer/Output/DescargadorVideo-Setup.exe` de **148.439.785 bytes**, SHA-256 `3e3a2dba415e8d1ebf545b64ce76776deedb4a29c64c1049cc3dffd2741ceddb`.
- **Prueba aislada:** instalación silenciosa código 0; FFmpeg/FFprobe 9.1 y Whisper presentes; el ejecutable instalado contiene `0.3.1`, `FFmpegThumbnailsConvertor`, `playlist_items` y la etiqueta PNG; arranque con entorno redirigido (ventana de condiciones de uso en perfil nuevo); desinstalación silenciosa código 0; temporales eliminados; datos reales intactos.
- **Publicación:** commit `1e20e99` en `main`, push a `origin`, tag `v0.3.1` y Release `v0.3.1` publicada el 2026-12-27 con `DescargadorVideo-Setup.exe` (148.439.785 bytes; SHA-256 `3e3a2dba415e8d1ebf545b64ce76776deedb4a29c64c1049cc3dffd2741ceddb`): https://github.com/simondiaz-marketing/descargador-video/releases/tag/v0.3.1
