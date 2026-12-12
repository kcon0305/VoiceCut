#define Version "1.0.0"
[Setup]
AppId=VoiceCut.Desktop.75A7FBC5-ED8A-465E-8EA6-95242D35FEF9
AppName=声线 VoiceCut
AppVersion={#Version}
AppPublisher=VoiceCut
VersionInfoVersion={#Version}.0
VersionInfoDescription=声线 VoiceCut 离线安装程序
DefaultDirName={localappdata}\Programs\VoiceCut
DefaultGroupName=声线 VoiceCut
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0.19041
OutputDir=..\dist
OutputBaseFilename=VoiceCut-Setup-{#Version}-x64
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\VoiceCut.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
RestartApplications=no
CloseApplications=yes
SetupLogging=no
[Languages]
Name: "zhcn"; MessagesFile: "ChineseSimplified.isl"
[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "快捷方式"
[Files]
Source: "..\dist\VoiceCut\VoiceCut.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\VoiceCut\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\VoiceCut\third-party\*"; DestDir: "{app}\third-party"; Flags: ignoreversion recursesubdirs
Source: "使用说明.txt"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\声线 VoiceCut"; Filename: "{app}\VoiceCut.exe"; WorkingDir: "{app}"
Name: "{group}\使用说明"; Filename: "{app}\使用说明.txt"
Name: "{userdesktop}\声线 VoiceCut"; Filename: "{app}\VoiceCut.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\VoiceCut.exe"; WorkingDir: "{app}"; Description: "启动声线 VoiceCut"; Flags: nowait postinstall skipifsilent
