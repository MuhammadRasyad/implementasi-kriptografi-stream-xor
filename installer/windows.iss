[Setup]
AppName=Catatan Privat
AppVersion=1.2.2
DefaultDirName={localappdata}\Programs\Catatan Privat
PrivilegesRequired=lowest
OutputDir=..\dist\v1.2.2
OutputBaseFilename=CatatanPrivat-Windows-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\dist\v1.2.2\CatatanPrivat\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Catatan Privat"; Filename: "{app}\CatatanPrivat.exe"
Name: "{autodesktop}\Catatan Privat"; Filename: "{app}\CatatanPrivat.exe"

[Run]
Filename: "{app}\CatatanPrivat.exe"; Description: "Buka Catatan Privat"; Flags: nowait postinstall skipifsilent
