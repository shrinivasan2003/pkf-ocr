; Inno Setup script — builds PKF-OCR-Setup-<version>.exe from the PyInstaller folder.
; Compile from the project root:  iscc build\installer.iss

#define AppName "PKF OCR"
#define AppVersion "1.0.0"
#define Firm "PKF Sridhar & Santhanam LLP"

[Setup]
AppId={{0EE3D701-75EC-453A-AF3E-D2A1F0BB53F9}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#Firm}
AppCopyright={#Firm}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=PKF-OCR-Setup-{#AppVersion}
SetupIconFile=..\app\assets\icon.ico
UninstallDisplayIcon={app}\PKF-OCR.exe
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
LicenseFile=..\licences\OCRia-nano-LICENSE.txt

[Files]
Source: "..\dist\PKF-OCR\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\PKF-OCR.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\PKF-OCR.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Run]
Filename: "{app}\PKF-OCR.exe"; Description: "Open {#AppName}"; Flags: nowait postinstall skipifsilent
