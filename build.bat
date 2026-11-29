@echo off
setlocal
cd /d "%~dp0"
set "RC=0"
set "APPNAME=SYREX SIMULATE"

REM ==========================================================================
REM  SYREX SIMULATE - one-click build (PyInstaller)
REM  Put this file next to app.py and double-click it.
REM  Result:  dist\SYREX SIMULATE\SYREX SIMULATE.exe
REM
REM  The exe runs on 64-bit Windows 10 (1809 or newer) and Windows 11 and needs
REM  NOTHING installed there: Python, Qt and the Visual C++ runtime are packed
REM  inside it. check_build.py verifies that at the end of every build.
REM
REM  Picks a 64-bit Python 3.10 - 3.15 (3.12 > 3.13 > 3.14 > 3.11 > python).
REM  PySide6 is pinned to 6.12 - the LAST Qt that runs on Windows 10.
REM  If the newest Python has no pygame wheel, it installs pygame-ce instead
REM  (same "import pygame", so app.py does not change).
REM ==========================================================================

echo.
echo  [0/6] Looking for a suitable Python ...

REM suitable = 64-bit and version 3.10 - 3.15: PySide6 6.12 only exists for those
set "OKPY=import sys,struct;sys.exit(0 if sys.version_info[:2] in [(3,10),(3,11),(3,12),(3,13),(3,14),(3,15)] and struct.calcsize('P')==8 else 1)"
set "BASEPY="
py -3.12 -c "%OKPY%" >nul 2>nul
if not errorlevel 1 set "BASEPY=py -3.12"
if defined BASEPY goto :gotpy
py -3.13 -c "%OKPY%" >nul 2>nul
if not errorlevel 1 set "BASEPY=py -3.13"
if defined BASEPY goto :gotpy
py -3.14 -c "%OKPY%" >nul 2>nul
if not errorlevel 1 set "BASEPY=py -3.14"
if defined BASEPY goto :gotpy
py -3.11 -c "%OKPY%" >nul 2>nul
if not errorlevel 1 set "BASEPY=py -3.11"
if defined BASEPY goto :gotpy
python -c "%OKPY%" >nul 2>nul
if not errorlevel 1 set "BASEPY=python"
if defined BASEPY goto :gotpy

echo  [ERROR] No suitable Python found.
python -c "import sys,struct;print('         (found: Python '+sys.version.split()[0]+', '+str(8*struct.calcsize('P'))+'-bit - not usable)')" 2>nul
echo          SYREX needs a 64-bit Python 3.10 - 3.15: only those have PySide6 6.12,
echo          the last Qt that runs on Windows 10.
echo          Install Python 3.12 (64-bit), tick "Add python.exe to PATH":
echo          https://www.python.org/downloads/windows/
goto :fail

:gotpy
%BASEPY% -c "import sys;print('        using Python '+sys.version.split()[0])"
%BASEPY% -c "import sys;print('        '+sys.executable)"

REM ---- reuse .venv only if it was created by the same Python version ----
if not exist ".venv\Scripts\python.exe" goto :mkvenv
%BASEPY% -c "import sys;print(sys.version_info[0],sys.version_info[1])" > "%TEMP%\syrex_want.txt" 2>nul
".venv\Scripts\python.exe" -c "import sys;print(sys.version_info[0],sys.version_info[1])" > "%TEMP%\syrex_have.txt" 2>nul
fc /b "%TEMP%\syrex_want.txt" "%TEMP%\syrex_have.txt" >nul 2>nul
if not errorlevel 1 goto :venvok
echo  [1/6] Old .venv uses a different Python - recreating it ...
rmdir /s /q .venv
:mkvenv
echo  [1/6] Creating virtual environment .venv ...
%BASEPY% -m venv .venv
if errorlevel 1 goto :fail
goto :venvready
:venvok
echo  [1/6] Reusing existing .venv (same Python version)
:venvready
set "PY=.venv\Scripts\python.exe"

echo  [2/6] Installing / updating dependencies (first run: 1-3 min) ...
REM vgamepad's own setup would pop up an OLD ViGEmBus driver installer (1.17) on
REM this build PC. Not needed: the release ships the official ViGEmBus 1.22.0
REM (redist\) - install that one if this PC does not have the driver yet.
set "VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true"
"%PY%" -m pip install --upgrade pip --quiet
REM PySide6 stays on 6.12: Qt 6.12 is the LAST Qt that runs on Windows 10.
REM A newer one would quietly make the exe Windows-11-only - do not raise it.
REM PyInstaller stays on 6.x: SYREX.spec is written for it.
"%PY%" -m pip install "PySide6==6.12.*" "pyinstaller>=6,<7" vgamepad --quiet
if errorlevel 1 goto :piperr

REM pygame must come as a ready wheel. On a brand-new Python the wheel can be
REM missing; then pygame-ce is used (drop-in: still "import pygame").
"%PY%" -m pip install pygame --only-binary=:all: --quiet
if not errorlevel 1 goto :depsok
echo   [note] No prebuilt pygame for this Python - installing pygame-ce instead ...
"%PY%" -m pip install pygame-ce --only-binary=:all: --quiet
if errorlevel 1 goto :piperr
:depsok
"%PY%" -c "import pygame, PySide6;print('        pygame '+pygame.version.ver+'   PySide6 '+PySide6.__version__)"

echo  [3/6] Checking that the sources compile ...
"%PY%" -m py_compile app.py
if errorlevel 1 goto :fail

echo  [4/6] Cleaning old build folders ...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist

echo  [5/6] Running PyInstaller (1-3 minutes) ...
"%PY%" -m PyInstaller SYREX.spec --noconfirm --clean
if errorlevel 1 goto :fail

REM ---- the virtual pads need vgamepad's ViGEmClient.dll inside the build ----
if "%SYREX_ONEFILE%"=="1" goto :dllok
dir /s /b "dist\%APPNAME%\ViGEmClient.dll" >nul 2>nul
if not errorlevel 1 goto :dllok
echo.
echo  [ERROR] ViGEmClient.dll is missing from dist\%APPNAME%\
echo          Without it the exe cannot create virtual pads. Make sure SYREX.spec
echo          is the current one, then run build.bat again.
goto :fail
:dllok

echo  [6/6] Copying optional assets next to the exe ...
if exist logo.png    copy /y "logo.png"    "dist\%APPNAME%\" >nul
if exist LICENSE.txt copy /y "LICENSE.txt" "dist\%APPNAME%\" >nul
if exist README.txt  copy /y "README.txt"  "dist\%APPNAME%\" >nul

REM ---- protection: no Python source may ever sit next to the finished exe ----
if exist "dist\%APPNAME%\app.py" del /q "dist\%APPNAME%\app.py"
for %%F in ("dist\%APPNAME%\*.py") do @if exist "%%~fF" del /q "%%~fF"

REM ---- will it run on a PC with NOTHING installed (no Python, no VC++)? ----
if not exist "check_build.py" goto :nocheck
"%PY%" check_build.py
if errorlevel 1 goto :fail
goto :checked
:nocheck
echo  [note] check_build.py is missing - the build was not checked.
:checked

echo.
echo  ================================================================
if "%SYREX_ONEFILE%"=="1" (
  echo   BUILD OK  ^(single file^)
  echo   exe:  dist\%APPNAME%.exe
  echo.
  echo   Fine for a quick test or a friend. For a public release use
  echo   make_release.bat instead: Setup + portable zip, faster start and
  echo   fewer antivirus false alarms than this single file.
) else (
  echo   BUILD OK
  echo   exe:  dist\%APPNAME%\%APPNAME%.exe
  echo.
  echo   For a release run make_release.bat - it builds again and makes
  echo   installer_out\SYREX_Setup_x.y.z.exe + the portable zip.
)
echo  ================================================================
echo.
if "%SYREX_ONEFILE%"=="1" (explorer "dist") else (explorer "dist\%APPNAME%")
goto :end

:piperr
echo.
echo  ================================================================
echo   INSTALLING DEPENDENCIES FAILED
echo   Most common cause: this Python version has no prebuilt wheels.
echo   Fix: install Python 3.12 (64-bit) and run build.bat again -
echo        it will pick 3.12 automatically and rebuild .venv.
echo        https://www.python.org/downloads/windows/
echo  ================================================================
set "RC=1"
goto :end

:fail
echo.
echo  ================================================================
echo   BUILD FAILED - read the error above.
echo   Tip: run build.bat from a normal cmd window (not as admin)
echo        so you can scroll back through the messages.
echo  ================================================================
set "RC=1"
:end
if not "%NO_PAUSE%"=="1" pause
endlocal & exit /b %RC%
