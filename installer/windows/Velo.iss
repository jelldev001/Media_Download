; Velo Windows installer — compiled by Inno Setup in GitHub Actions.
#define MyAppName "Velo"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0-beta.2"
#endif
#define MyAppPublisher "Jelly"
#define MyAppExeName "Velo.exe"

[Setup]
AppId={{A16CDE72-7B1B-4D3D-AF9F-71667EA1A131}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\Velo
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=Velo-Setup-Windows-x64
SetupIconFile=..\..\assets\velo.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "..\..\dist\Velo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Velo"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Velo"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Velo"; Flags: nowait postinstall skipifsilent
