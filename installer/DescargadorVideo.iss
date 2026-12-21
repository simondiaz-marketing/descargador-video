; Script de Inno Setup 6 para el instalador clásico de Descargador de video.
;
; Antes de compilar, revisa las variables de la sección "Datos de la aplicación".
; Compilación (desde la raíz del proyecto, con Inno Setup 6 instalado):
;   ISCC.exe installer\DescargadorVideo.iss
; Salida:
;   installer\Output\DescargadorVideo-Setup.exe

; ---------------------------------------------------------------------------
; Datos de la aplicación (edítalos aquí si cambian)
; ---------------------------------------------------------------------------
#define MyAppName "Descargador de video"
#define MyAppVersion "0.2.1"
#define MyAppPublisher "Descargador de video"
#define MyAppExeName "DescargadorVideo.exe"

; Identificador estable de la aplicación. No lo cambies entre versiones:
; permite que el instalador reconozca y actualice una instalación anterior.
#define MyAppId "{{02781077-03CB-46AF-AFF3-24E6A53D0E89}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} Setup
VersionInfoProductName={#MyAppName}
VersionInfoVersion={#MyAppVersion}.0

; Instalación por usuario, sin administrador:
;   - {autopf} se traduce a {localappdata}\Programs (no a Program Files).
;   - No se muestra UAC ni se piden permisos de administrador.
;   - Los accesos directos y el desinstalador quedan en el perfil del usuario.
; Si alguna vez se necesita una instalación para todos los usuarios, habría que
; cambiar PrivilegesRequired a admin (o permitir la anulación) y revisar las
; rutas de datos, que siguen estando en %APPDATA% del usuario.
PrivilegesRequired=lowest
DefaultDirName={autopf}\DescargadorVideo
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
AllowNoIcons=yes

; El ejecutable empaquetado es de 64 bits.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

; Salida y apariencia
OutputDir=Output
OutputBaseFilename=DescargadorVideo-Setup
SetupIconFile=..\assets\icon.ico
WizardStyle=modern
Uninstallable=yes
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

; Compresión solicitada
Compression=lzma2
SolidCompression=yes

; Actualizaciones: al ejecutar un instalador nuevo encima de una instalación
; existente, Inno Setup usa Restart Manager para cerrar la app si está abierta
; y la vuelve a abrir al terminar (si no se instaló en modo silencioso).
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
; Marcada por defecto; el usuario puede desmarcarla si no quiere el acceso directo.
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; Copia toda la salida de PyInstaller (--onedir), incluidas _internal y yt_dlp.
Source: "..\dist\DescargadorVideo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Acceso directo en el menú Inicio (siempre) y en el escritorio (tarea marcada por defecto).
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; Nota: no se borran los datos del usuario (%APPDATA%\DescargadorVideo y la
; carpeta de descargas elegida) al desinstalar. El desinstalador solo elimina
; los archivos instalados en {app}.
