; Instalador do Processador de Faturas
; Instala em %LOCALAPPDATA%\Programs\ProcessadorDeFaturas

#define MyAppName "Processador de Faturas"
#define MyAppVersion "1.0"
#define MyAppExeName "runtime\pythonw.exe"

[Setup]
AppId={{8F9C3C44-7A3B-4E91-9A0E-3C2B4D12A901}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\ProcessadorDeFaturas
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist_instalador
OutputBaseFilename=Instalar_ProcessadorDeFaturas
SetupIconFile=..\src\assets\app_icon.ico
UninstallDisplayIcon={app}\src\assets\app_icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"; Flags: checkedonce

[Files]
Source: "runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\src\*"; DestDir: "{app}\src"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__,*.pyc"
Source: "..\Fatura detalhada para preencher.xlsx"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: """{app}\src\app_faturas.py"""; WorkingDir: "{app}"; IconFilename: "{app}\src\assets\app_icon.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Parameters: """{app}\src\app_faturas.py"""; WorkingDir: "{app}"; IconFilename: "{app}\src\assets\app_icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Parameters: """{app}\src\app_faturas.py"""; WorkingDir: "{app}"; Description: "Abrir {#MyAppName} agora"; Flags: nowait postinstall skipifsilent
