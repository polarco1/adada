#define MyAppName "VendettaEditor"
#define MyAppVersion "3.2.0"
#define MyAppPublisher "Vendetta"
#define MyAppExeName "VendettaEditor.exe"

[Setup]
AppId={{B54A5F72-1D2D-4A39-AB79-2C2D92FAD8C1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\VendettaEditor
DefaultGroupName=VendettaEditor
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist-installer
OutputBaseFilename=VendettaEditor-Setup-{#MyAppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\VendettaEditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\VendettaEditor"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\VendettaEditor"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch VendettaEditor"; Flags: postinstall nowait skipifsilent
