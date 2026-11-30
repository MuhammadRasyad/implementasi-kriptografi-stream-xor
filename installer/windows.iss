[Setup]
AppName=Catatan Privat
AppVersion=1.2.3
DefaultDirName={localappdata}\Programs\Catatan Privat
DefaultGroupName=Catatan Privat
AllowNoIcons=yes
PrivilegesRequired=lowest
OutputDir=..\dist\v1.2.3
OutputBaseFilename=CatatanPrivat-Windows-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\dist\v1.2.3\CatatanPrivat\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\database.sql"; DestDir: "{app}"; Flags: ignoreversion

[Tasks]
Name: "desktopicon"; Description: "Buat pintasan di Desktop"

[Icons]
Name: "{group}\Catatan Privat"; Filename: "{app}\CatatanPrivat.exe"
Name: "{autodesktop}\Catatan Privat"; Filename: "{app}\CatatanPrivat.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CatatanPrivat.exe"; Description: "Buka Catatan Privat"; Flags: nowait postinstall skipifsilent
