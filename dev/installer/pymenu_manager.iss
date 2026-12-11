#ifndef AppVersion
  #define AppVersion "4.4.0"
#endif
#ifndef PayloadDir
  #error PayloadDir must be supplied by build_installer.py
#endif
#ifndef ReleaseDir
  #error ReleaseDir must be supplied by build_installer.py
#endif

[Setup]
AppId={{C8C0721D-FCFD-4B51-965A-77CDE71354A8}
AppName=PyMenu Manager
AppVersion={#AppVersion}
AppPublisher=JaminFX
DefaultDirName={code:GetDefaultDirectory}
DefaultGroupName=PyMenu Manager
AppendDefaultDirName=no
UsePreviousAppDir=no
DisableDirPage=no
DisableProgramGroupPage=no
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
WizardSizePercent=110
SetupIconFile=..\..\src\logo.ico
UninstallDisplayIcon={app}\PyMenuManager.exe
OutputDir={#ReleaseDir}
OutputBaseFilename=PyMenuManager-Setup-v{#AppVersion}-x64
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=yes
CloseApplicationsFilter=PyMenuManager.exe
RestartApplications=no
SetupLogging=yes
InfoBeforeFile=..\..\docs\安装说明.txt
ShowLanguageDialog=no

[Languages]
Name: "chinesesimp"; MessagesFile: "vendor\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式："

[Files]
; Personal configuration, icons and scripts are never installer-owned files.
Source: "{#PayloadDir}\PyMenuManager.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PayloadDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PayloadDir}\使用说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PayloadDir}\更新说明.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PayloadDir}\LUCIDE-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PayloadDir}\PYTHON-LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PayloadDir}\SHA256SUMS.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\PyMenu Manager"; Filename: "{app}\PyMenuManager.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\PyMenu Manager"; Filename: "{app}\PyMenuManager.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\PyMenuManager.exe"; Description: "运行 PyMenu Manager"; Flags: nowait postinstall skipifsilent

[Code]
function GetDefaultDirectory(Param: String): String;
var PreviousDirectory, PreviousVersion: String;
begin
  Result := ExpandConstant('{localappdata}\Programs\PyMenu Manager');
  { 4.3.7 could accidentally register the development folder. Reset that
    release's remembered default; keep deliberate locations from fixed releases. }
  if RegQueryStringValue(HKCU64,
       'Software\Microsoft\Windows\CurrentVersion\Uninstall\{C8C0721D-FCFD-4B51-965A-77CDE71354A8}_is1',
       'DisplayVersion', PreviousVersion) and
     (PreviousVersion <> '') and (PreviousVersion <> '4.3.7') and
     RegQueryStringValue(HKCU64,
       'Software\Microsoft\Windows\CurrentVersion\Uninstall\{C8C0721D-FCFD-4B51-965A-77CDE71354A8}_is1',
       'InstallLocation', PreviousDirectory) and (PreviousDirectory <> '') then
    Result := PreviousDirectory;
end;

procedure InitializeWizard;
begin
  Log('DefaultInstallDirectory=' + GetDefaultDirectory(''));
end;
