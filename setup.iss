; Script Inno Setup para empacotamento do MossView no Windows
; Compilado após gerar dist\MossView-Portable-Windows.exe

#ifndef MyAppName
#define MyAppName "MossView"
#endif
#ifndef MyAppId
#define MyAppId "8F4E5B8A-2C9B-4A6D-9B7A-1E3D5F6A7B8C"
#endif
#ifndef MyAppVersion
#define MyAppVersion 1.0.2
#endif
#define MyAppPublisher "MossView"
#define MyAppExeName "MossView.exe"

[Setup]
AppId={{{#MyAppId}}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DisableDirPage=no
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=dist\installer
OutputBaseFilename=MossView-Setup-{#MyAppVersion}
SetupIconFile=core-app\assets\icon\mossview-logo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "dist\MossView-Portable-Windows.exe"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

