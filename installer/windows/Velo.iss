; Velo Windows installer — compiled by Inno Setup in GitHub Actions.
; ค่าคงที่ที่ใช้ร่วมกันในหน้าต่างและข้อมูลของตัวติดตั้ง
#define MyAppName "Velo"
#ifndef MyAppVersion
  #define MyAppVersion "0.1.0"
#endif
#define MyAppPublisher "Jelly"
#define MyAppExeName "Velo.exe"

; กำหนดข้อมูลผลิตภัณฑ์ ตำแหน่งติดตั้ง สถาปัตยกรรม และรูปแบบการบีบอัด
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

; ระบุภาษาที่ใช้ในหน้าต่างตัวติดตั้ง
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

; กำหนดงานเสริมที่ผู้ใช้เลือกได้ระหว่างติดตั้ง
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

; ระบุไฟล์จากโฟลเดอร์ Build ที่ต้องคัดลอกลงเครื่องผู้ใช้
[Files]
Source: "..\..\dist\Velo\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; กำหนด Shortcut ใน Start Menu และ Desktop
[Icons]
Name: "{group}\Velo"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Velo"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

; กำหนดการเปิดแอปหลังการติดตั้งเสร็จสิ้น
[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Velo"; Flags: nowait postinstall skipifsilent
