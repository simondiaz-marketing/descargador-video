; Script de Inno Setup 6 para el instalador clásico de Descargador de video.
; Actualizado: Whisper como componente opcional.
;
; Compilación (desde la raíz del proyecto, con Inno Setup 6 instalado):
;   ISCC.exe installer\DescargadorVideo.iss
; Salida:
;   installer\Output\DescargadorVideo-Setup.exe

#define MyAppName "Descargador de video"
#define MyAppVersion "0.3.0"
#define MyAppPublisher "Descargador de video"
#define MyAppExeName "DescargadorVideo.exe"
#define MyAppId "{{02781077-03CB-46AF-AFF3-24E6A53D0E89}}"
; Carpeta generada por PyInstaller; se puede sobrescribir con /DMyDistDir=...
#ifndef MyDistDir
  #define MyDistDir "..\dist\DescargadorVideo"
#endif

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

; Actualizaciones: al ejecutar un instalador nuevo encima de una instalación
; existente, Inno Setup usa Restart Manager para cerrar la app si está abierta
; y la vuelve a abrir al terminar (si no se instaló en modo silencioso).
CloseApplications=yes
RestartApplications=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

; Componente opcional Whisper (marcado por defecto; se puede desmarcar).
[Components]
Name: "whisper"; Description: "Soporte de transcripción con Whisper (faster-whisper, CTranslate2, av y modelos de voz). Si la desmarcáis, la instalación será más rápida y la app no tendrá las bibliotecas de IA."

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Copia toda la salida de PyInstaller (--onedir), incluidas _internal y yt_dlp.
Source: "{#MyDistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; Si el usuario NO marca "whisper", se borran al terminar la instalación las
; carpetas de las bibliotecas de IA para dejar la app más ligera.
; (InstallDelete se ejecuta antes de copiar los archivos, por eso se usa Code.)
[Code]
procedure EliminarWhisper();
begin
  DelTree(ExpandConstant('{app}\_internal\faster_whisper'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\faster_whisper-1.2.1.dist-info'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\ctranslate2'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\ctranslate2-4.9.5.dist-info'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\av'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\av-18.0.0.dist-info'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\av.libs'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\huggingface_hub'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\huggingface_hub-2.8.0.dist-info'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\hf_xet'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\onnxruntime'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\tokenizers'), True, True, True);
  DelTree(ExpandConstant('{app}\_internal\tokenizers-0.23.3.dist-info'), True, True, True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and (not WizardIsComponentSelected('whisper')) then
    EliminarWhisper();
end;
