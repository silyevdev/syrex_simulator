; ===========================================================================
;  SYREX SIMULATE - Inno Setup installer script (Inno Setup 7 or 6)
;  Produces: installer_out\SYREX_Setup_<version>.exe
;
;  HOW TO USE
;    Easiest: double-click make_release.bat - it builds the exe, this installer
;    and the portable zip in one go.
;    By hand:
;      1. run build.bat first  ->  dist\SYREX SIMULATE\SYREX SIMULATE.exe
;      2. install Inno Setup 7 (or 6)  (https://jrsoftware.org/isdl.php)
;      3. open this file and press F9 (Build > Compile)
;
;  VERSION: taken from the built exe, i.e. from version_info.txt. Change it
;  there only - it is never typed into this file.
;
;  DRIVER: the virtual pads need the ViGEmBus driver (once per PC, admin rights).
;    redist\ViGEmBus_1.22.0_x64_x86_arm64.exe - the official, signed setup - is
;    packed into this installer. When the driver is missing, Setup shows a
;    ticked task "Install the ViGEmBus driver" and runs that setup at the end
;    (Windows asks for admin rights once). A copy stays in {app}\driver, so the
;    app's Settings > INSTALL DRIVER button can run it later too, offline.
;
;  WHO CAN INSTALL IT: 64-bit Windows 10 version 1809 or newer, and Windows 11.
;    Nothing else is needed on that PC - Python, Qt and the Visual C++ runtime
;    are inside the exe (build.bat / check_build.py make sure of it).
;    Older Windows (7, 8, 8.1, Windows 10 before 1809) and 32-bit Windows get a
;    clear message instead of an app that would not start.
;
;  DESIGN NOTE - why "{localappdata}" and not "Program Files":
;    app.py writes its config/log next to the exe (app_dir()):
;      syrex_simulate_config.json , syrex_log.txt
;    A normal user cannot write into C:\Program Files, so the app would
;    fail to save settings there. Installing per-user into
;    %LOCALAPPDATA%\SYREX SIMULATE keeps the code untouched AND writable,
;    and needs no admin rights at all.
; ===========================================================================

#define MyAppName        "SYREX SIMULATE"
#define MyAppPublisher   "SYREX"
#define MyAppURL         "https://t.me/SiLYEV"
#define MyAppExeName     "SYREX SIMULATE.exe"
#define MyBuildDir       "dist\SYREX SIMULATE"
#define ViGEmSetup       "ViGEmBus_1.22.0_x64_x86_arm64.exe"

; The version = "ProductVersion" of the built exe (written there from version_info.txt)
#define MyAppExePath     AddBackslash(AddBackslash(SourcePath) + MyBuildDir) + MyAppExeName
#if !FileExists(MyAppExePath)
  #error dist\SYREX SIMULATE\SYREX SIMULATE.exe not found - run build.bat (or make_release.bat) first.
#endif
#define MyAppVersion     GetStringFileInfo(MyAppExePath, "ProductVersion")
#if MyAppVersion == ""
  #error The exe has no version information - check version_info.txt and SYREX.spec, then build again.
#endif

[Setup]
; Keep this AppId identical between releases: it is the app identity Windows
; uses for upgrade-in-place and for the "Apps & features" entry.
AppId={{7A3E1C6D-52B4-4E8A-9D31-5C8F2B0E7A44}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion={#MyAppVersion}
DefaultDirName={localappdata}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
; Windows 10 version 1809 (build 17763) or newer / any Windows 11: the oldest
; Windows that Qt 6.12 - the app's user interface - runs on.
MinVersion=10.0.17763
OutputDir=installer_out
OutputBaseFilename=SYREX_Setup_{#MyAppVersion}
SetupIconFile=syrex.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
; ArchitecturesInstallIn64BitMode is intentionally omitted: everything goes to
; %LOCALAPPDATA% (no Program Files / registry redirection to worry about), so
; the script stays compatible with every Inno Setup 6.x and 7.x version.
; (The 64-bit Windows check is done in [Code] / InitializeSetup for the same reason.)

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
; Persian wizard (optional): download "Farsi.isl" from the Inno Setup
; translations page, put it next to this file, then uncomment:
; Name: "farsi"; MessagesFile: "compiler:Languages\Farsi.isl"

[Messages]
; Setup shows this message when Windows is older than MinVersion (Windows 7 / 8 / 8.1,
; Windows 10 before version 1809) - Inno Setup 6 and 7 both use this one for that.
; The Persian line sits between two INVISIBLE right-to-left marks (U+202B ... U+202C):
; without them Windows would show its words in the wrong order. Keep them when editing.
WindowsVersionNotSupported=‫برای SYREX SIMULATE ویندوز ۱۰ ۶۴ بیتی (نسخه‌ی 1809 یا جدیدتر) یا ویندوز ۱۱ لازم است.‬%n%nSYREX SIMULATE needs 64-bit Windows 10 (version 1809 or newer) or Windows 11.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
; Only shown while the driver is missing on this PC - and ticked by default.
Name: "vigembus"; Description: "Install the ViGEmBus driver (required - asks for admin rights once)"; GroupDescription: "Driver:"; Check: not ViGEmInstalled

[Files]
; The app itself. Settings or a log that a test run may have left in dist\ are
; never packed: on every update they would overwrite the user's own settings.
Source: "{#MyBuildDir}\*"; DestDir: "{app}"; Excludes: "syrex_simulate_config.json,syrex_pad_config.json,syrex_log.txt,.syrex_write_test"; Flags: ignoreversion recursesubdirs createallsubdirs
; ViGEmBus driver setup + its licence (BSD-3-Clause: the licence text ships with it).
Source: "redist\{#ViGEmSetup}"; DestDir: "{app}\driver"; Flags: ignoreversion
Source: "redist\ViGEmBus_LICENSE.txt"; DestDir: "{app}\driver"; Flags: ignoreversion

[InstallDelete]
; On an upgrade, remove leftovers of older versions (kept: the user's settings).
Type: filesandordirs; Name: "{app}\app.py"
Type: filesandordirs; Name: "{app}\*.pyc"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Uncomment if the user's settings + log should be wiped on uninstall.
; (Left commented = settings survive an uninstall/upgrade, which is nicer.)
; The ViGEmBus driver itself is NOT removed: other programs (DS4Windows ...) use it too.
; Type: files; Name: "{app}\syrex_simulate_config.json"
; Type: files; Name: "{app}\syrex_log.txt"

[Code]
{ True once the ViGEmBus driver is installed on this PC (its service key exists).
  HKLM\SYSTEM is shared by 32- and 64-bit programs, so no registry view is needed. }
function ViGEmInstalled(): Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

{ RtlOn ... RtlOff around a Persian line = invisible right-to-left marks, so Windows
  shows the words of that line in the right order (also when it mixes in English).
  (Never start a script line with "#" - the preprocessor would take it as a directive.) }
const
  RtlOn = #$202B;
  RtlOff = #$202C;

{ The app is a 64-bit program (PySide6 only exists for 64-bit Windows). }
function InitializeSetup(): Boolean;
begin
  Result := IsWin64;
  if not Result then
    SuppressibleMsgBox(RtlOn + 'SYREX SIMULATE فقط روی ویندوز ۶۴ بیتی اجرا می‌شود.' + RtlOff + #13#10 + #13#10 +
                       'SYREX SIMULATE needs a 64-bit version of Windows.',
                       mbCriticalError, MB_OK, IDOK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  DriverSetup: String;
  ResultCode: Integer;
begin
  if (CurStep = ssPostInstall) and (not WizardSilent()) and
     WizardIsTaskSelected('vigembus') and (not ViGEmInstalled()) then
  begin
    DriverSetup := ExpandConstant('{app}\driver\{#ViGEmSetup}');
    WizardForm.StatusLabel.Caption := 'Installing the ViGEmBus driver ...';
    Log('Starting the ViGEmBus driver setup (admin rights): ' + DriverSetup);
    { "runas" starts the driver setup with admin rights (Windows shows its UAC
      prompt) - this installer itself runs without them. Setup waits until the
      driver setup window is closed. }
    if ShellExec('runas', DriverSetup, '', '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
      Log(Format('ViGEmBus driver setup finished (exit code %d).', [ResultCode]))
    else
    begin
      Log(Format('ViGEmBus driver setup did not start (code %d): %s', [ResultCode, SysErrorMessage(ResultCode)]));
      SuppressibleMsgBox(RtlOn + 'درایور ViGEmBus نصب نشد (احتمالاً اجازه‌ی Administrator داده نشد).' + RtlOff + #13#10 +
                         RtlOn + 'بعداً از داخل برنامه نصبش کنید: تنظیمات ← نصب درایور.' + RtlOff + #13#10 + #13#10 +
                         'The ViGEmBus driver was not installed (admin rights were probably declined).' + #13#10 +
                         'Install it later in the app: Settings > INSTALL DRIVER.',
                         mbInformation, MB_OK, IDOK);
    end;
  end;
end;
