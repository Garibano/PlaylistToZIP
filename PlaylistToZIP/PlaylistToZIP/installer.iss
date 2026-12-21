; Inno Setup betiği (https://jrsoftware.org/isinfo.php)
; Derleme:  iscc installer.iss   (sürümü değiştirmek için: iscc /DMyAppVersion=1.2.3 installer.iss)

#define MyAppName "YT Music MP3 ZIP"
#define MyAppExe "YTMusicMP3Zip.exe"
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif

[Setup]
AppId={{B7A1D2E4-5C3F-4E8A-9D61-2F7C0A9B4E13}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\YTMusicMP3Zip
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
; Yönetici izni gerekmez, kullanıcıya kurulur
PrivilegesRequired=lowest
OutputDir=installer_output
OutputBaseFilename=YTMusicMP3Zip-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExe}

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Ek görevler:"; Flags: unchecked

[Files]
Source: "dist\{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
; ffmpeg yüklü değilse uygulama kendi kendini çağırıp ffmpeg'i indirir; yüklüyse bu adım atlanır.
Filename: "{app}\{#MyAppExe}"; Parameters: "--install-ffmpeg"; StatusMsg: "ffmpeg indiriliyor (yalnızca bir kez, birkaç dakika sürebilir)..."; Flags: runhidden; Check: NeedsFFmpeg
Filename: "{app}\{#MyAppExe}"; Description: "Uygulamayı şimdi başlat"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Uygulamanın indirdiği ffmpeg kopyası da silinsin (sistemdeki ffmpeg'e dokunulmaz)
Type: filesandordirs; Name: "{localappdata}\YTMusicMP3Zip"

[Code]
function NeedsFFmpeg: Boolean;
var
  ResultCode: Integer;
begin
  Result := True;
  // 1) PATH'te ffmpeg var mı?
  if Exec(ExpandConstant('{cmd}'), '/C where ffmpeg', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) and (ResultCode = 0) then
    Result := False
  // 2) winget kisayolu
  else if FileExists(ExpandConstant('{localappdata}\Microsoft\WinGet\Links\ffmpeg.exe')) then
    Result := False
  // 3) uygulamanın daha önce indirdiği kopya
  else if FileExists(ExpandConstant('{localappdata}\YTMusicMP3Zip\ffmpeg\ffmpeg.exe')) then
    Result := False;
end;
