; Inno Setup script for the Magic Card Explorer Windows installer.
;
; Built by packaging/build_windows.ps1 (and by the release workflow) after
; PyInstaller has produced dist\MagicCardExplorer\.
;
; Design goals, in order:
;   1. No admin rights. Installing per-user into LocalAppData means Windows
;      never shows a UAC elevation prompt, which is the single scariest step
;      for a non-technical installer.
;   2. No decisions. Every optional wizard page is disabled, so the flow is
;      "double-click, wait, done".

#define AppName        "Magic Card Explorer"
#define AppPublisher   "zmunro"
#define AppURL         "https://github.com/zmunro/Magic-Card-Explorer"
#define AppExeName     "MagicCardExplorer.exe"

; Passed in by the build script; falls back to the VERSION file's contents.
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8F2A5C41-9D3E-4B7A-B6C2-1E9D4A7F30B5}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}/releases

; --- per-user install: no UAC prompt -------------------------------------
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}

; --- strip the wizard down to almost nothing -----------------------------
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
ShowLanguageDialog=no
WizardStyle=modern

; --- output ---------------------------------------------------------------
OutputDir=..\dist
; No version in the name, so /releases/latest/download/<name> stays valid.
OutputBaseFilename=Magic-Card-Explorer-Windows-Setup
SetupIconFile=icons\icon.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
; "x64" rather than the newer "x64compatible": the latter is a hard error on
; Inno Setup below 6.3, while "x64" compiles on every 6.x (with at most a
; deprecation warning) and still covers Windows-on-ARM via emulation.
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
; Keeps the download honest about what it is in the Windows file properties.
VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} Setup

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a shortcut on my Desktop"; \
  GroupDescription: "Shortcuts:"

[Files]
; The whole PyInstaller output tree — Python and Qt are bundled inside, so
; nothing else needs installing on the machine.
Source: "..\dist\MagicCardExplorer\*"; DestDir: "{app}"; \
  Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; \
  Tasks: desktopicon

[Run]
; Launch straight from the last page so the app opens without the user having
; to go looking for it.
Filename: "{app}\{#AppExeName}"; Description: "Open {#AppName} now"; \
  Flags: nowait postinstall skipifsilent

[UninstallDelete]
; PyInstaller writes nothing outside {app}; saved cards deliberately live in
; %APPDATA% and are left alone so a reinstall keeps them.
Type: filesandordirs; Name: "{app}"
