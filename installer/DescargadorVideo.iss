; Script de Inno Setup 6 para el instalador clásico de Descargador de video.
; Actualizado: Whisper como componente opcional.
;
; Compilación (desde la raíz del proyecto, con Inno Setup 6 instalado):
;   ISCC.exe installer\DescargadorVideo.iss
; Salida:
;   installer\Output\DescargadorVideo-Setup.exe

#define MyAppName "Descargador de video"
#define MyAppVersion "0.2.1"
#define MyAppPublisher "Descargador de video"
#define MyAppExeName "DescargadorVideo.exe"
#define MyAppId "{{02781077-03CB-46AF-AFF3-24E6A53D0E89}}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
PrivilegesRequired=lowest
DefaultDirName={autopf}\DescargadorVideo
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
AllowNoIcons=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=Output
OutputBaseFilename=DescargadorVideo-Setup
SetupIconFile=..\assets\icon.ico
WizardStyle=modern
Uninstallable=yes
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
LicenseFile=..\TERMS_OF_USE.txt
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

; Componente opcional Whisper
[Components]
name: "whisper"; description: "Soporte de transcripción con Whisper (faster-whisper, CTranslate2, av y modelos de voz). Si la desmarcáis, la instalación será más rápida y la app no tendrá las bibliotecas de IA."; flags: default

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Copia toda la salida de PyInstaller (--onedir), incluidas _internal y yt_dlp.
Source: "..\dist\DescargadorVideo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; Si el usuario NO marca "whisper", se borran después de la instalación las
; carpetas de las bibliotecas de IA para dejar la app más ligera.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal\faster_whisper"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\faster_whisper-1.2.1.dist-info"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\ctranslate2"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\ctranslate2-4.9.5.dist-info"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\av"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\av-18.0.0.dist-info"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\av.libs"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\huggingface_hub"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\huggingface_hub-2.8.0.dist-info"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\hf_xet"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\onnxruntime"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\tokenizers"; Check: WhisperNoSeleccionado
Type: filesandordirs; Name: "{app}\_internal\tokenizers-0.23.3.dist-info"; Check: WhisperNoSeleccionado

[Code]
function WhisperNoSeleccionado(): Boolean;
begin
  Result := not IsComponentSelected('whisper');
end;
