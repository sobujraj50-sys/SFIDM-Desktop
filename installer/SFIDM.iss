; SFIDM Desktop — Windows installer (Inno Setup 6)
; Built automatically by GitHub Actions. Version is passed in with /DAppVersion=x.y.z

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7C2B7E3A-5F1D-4E8B-9A61-5F1D1E0A1D10}
AppName=SFIDM Desktop
AppVersion={#AppVersion}
AppVerName=SFIDM Desktop {#AppVersion}
AppPublisher=sobujraj50-sys
AppPublisherURL=https://github.com/sobujraj50-sys/SFIDM-Desktop
DefaultDirName={autopf}\SFIDM
DefaultGroupName=SFIDM
DisableProgramGroupPage=yes
; Install without admin password (goes to the user's own Programs folder).
; The user can still pick "Install for all users" on the first screen.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\Output
OutputBaseFilename=SFIDM-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\SFIDM.exe
UninstallDisplayName=SFIDM Desktop
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "Start SFIDM when Windows starts"; GroupDescription: "Other:"; Flags: unchecked

[Files]
Source: "..\dist\SFIDM\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\SFIDM Desktop"; Filename: "{app}\SFIDM.exe"
Name: "{autodesktop}\SFIDM Desktop"; Filename: "{app}\SFIDM.exe"; Tasks: desktopicon
Name: "{userstartup}\SFIDM Desktop"; Filename: "{app}\SFIDM.exe"; Tasks: startup

[Run]
Filename: "{app}\SFIDM.exe"; Description: "{cm:LaunchProgram,SFIDM Desktop}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
