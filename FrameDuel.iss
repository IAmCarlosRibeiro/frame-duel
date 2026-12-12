[Setup]
AppId=FrameDuel.CarlosRibeiro
AppName=Frame Duel
AppVersion=1.2.2
DefaultDirName={localappdata}\Programs\Frame Duel
DefaultGroupName=Frame Duel
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayIcon={app}\FrameDuel.exe
SetupIconFile=FrameDuel.ico
OutputDir=release
OutputBaseFilename=FrameDuel-Setup-1.2.2-x64
WizardStyle=modern
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"

[Files]
Source: "dist\FrameDuel\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Frame Duel"; Filename: "{app}\FrameDuel.exe"
Name: "{userdesktop}\Frame Duel"; Filename: "{app}\FrameDuel.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FrameDuel.exe"; Description: "Abrir Frame Duel"; Flags: nowait postinstall skipifsilent
