#ifndef Ver
#define Ver "2.0.0"
#endif
[Setup]
AppId={{7C1B9E52-4F0A-4E55-9C4B-8A3D5F7E9002}
AppName=Playlist to ZIP
AppVersion={#Ver}
DefaultDirName={autopf}\PlaylistToZIP
DefaultGroupName=Playlist to ZIP
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=out
OutputBaseFilename=PlaylistToZIP-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\PlaylistToZIP.exe
WizardStyle=modern
WizardImageFile=assets\wizard.bmp
WizardSmallImageFile=assets\small.bmp
DisableWelcomePage=no
Compression=lzma2/max
SolidCompression=yes
[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"
[Files]
Source: "dist\PlaylistToZIP\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "bin\*"; DestDir: "{app}\bin"; Flags: ignoreversion
[Icons]
Name: "{group}\Playlist to ZIP"; Filename: "{app}\PlaylistToZIP.exe"
Name: "{autodesktop}\Playlist to ZIP"; Filename: "{app}\PlaylistToZIP.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\PlaylistToZIP.exe"; Description: "{cm:LaunchProgram,Playlist to ZIP}"; Flags: nowait postinstall skipifsilent
Filename: "{app}\PlaylistToZIP.exe"; Flags: nowait; Check: WizardSilent
