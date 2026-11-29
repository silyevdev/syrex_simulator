@echo off
setlocal
cd /d "%~dp0"

REM ==========================================================================
REM  SYREX SIMULATE - ONE CLICK RELEASE
REM    1) builds the exe              (PyInstaller, normal folder build)
REM    2) compiles the installer      (Inno Setup 7 or 6)
REM    3) packs the portable zip      (make_portable.py)
REM  Result, folder installer_out:
REM    SYREX_Setup_x.y.z.exe               - the main download (recommended)
REM    SYREX_SIMULATE_Portable_x.y.z.zip   - optional, runs without installing
REM
REM  Needs: Python + Inno Setup 7 (or 6).  Put this file next to app.py.
REM  The ViGEmBus driver is fetched automatically (SHA-256 checked) when it is
REM  missing from redist\ - no download is needed beforehand.
REM  The version number is set in ONE place only: version_info.txt
REM ==========================================================================

set "NO_PAUSE=1"
set "PF86=%ProgramFiles(x86)%"
set "PF=%ProgramFiles%"
REM the real 64-bit "Program Files", even when this runs from a 32-bit program
set "PF64=%ProgramW6432%"
set "LAP=%LocalAppData%"
set "DRIVER=redist\ViGEmBus_1.22.0_x64_x86_arm64.exe"
set "DRIVER_URL=https://github.com/nefarius/ViGEmBus/releases/download/v1.22.0/ViGEmBus_1.22.0_x64_x86_arm64.exe"
set "DRIVER_SHA=89220A7865076B342892F98865F3499FB7C4CFD673159E89D352C360FD014C6A"
set "DRIVER_LICENSE_URL=https://raw.githubusercontent.com/nefarius/ViGEmBus/v1.22.0/LICENSE"

REM If the driver is missing it is downloaded from the official Nefarius release
REM and verified against DRIVER_SHA (the SHA-256 in redist\SOURCE.txt).
if exist "%DRIVER%" goto :havedriver
echo.
echo  [info] %DRIVER% is missing - downloading the official ViGEmBus 1.22.0
echo         driver from its GitHub release ...
if not exist redist mkdir redist
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing -Uri '%DRIVER_URL%' -OutFile '%DRIVER%'; exit 0 } catch { exit 2 }"
if errorlevel 1 goto :driverdl_fail
set "SHA="
for /f "usebackq delims=" %%H in (`powershell -NoProfile -Command "(Get-FileHash '%CD%\%DRIVER%' -Algorithm SHA256).Hash"`) do set "SHA=%%H"
if /i not "%SHA%"=="%DRIVER_SHA%" goto :driverhash_fail
if not exist redist\ViGEmBus_LICENSE.txt powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -UseBasicParsing -Uri '%DRIVER_LICENSE_URL%' -OutFile 'redist\ViGEmBus_LICENSE.txt'; exit 0 } catch { exit 2 }" >nul
echo  [info] driver downloaded and verified (SHA-256 OK).
goto :havedriver

:driverdl_fail
echo.
echo  [ERROR] could not download the driver (no internet? proxy? firewall?).
echo          Download ViGEmBus_1.22.0_x64_x86_arm64.exe manually from
echo          https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0
echo          and put it into the redist folder next to this file.
goto :fail

:driverhash_fail
echo.
echo  [ERROR] the downloaded driver does NOT match the expected SHA-256.
echo          Deleting it for safety. Download it manually instead:
echo          https://github.com/nefarius/ViGEmBus/releases/tag/v1.22.0
del /q "%DRIVER%"
goto :fail
:havedriver

echo.
echo  ================ STEP 1/3 : building the exe =================
call build.bat
if errorlevel 1 goto :fail

echo.
echo  ================ STEP 2/3 : compiling the installer ==========
set "ISCC="
if defined PF64 if exist "%PF64%\Inno Setup 7\ISCC.exe" set "ISCC=%PF64%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%PF%\Inno Setup 7\ISCC.exe" set "ISCC=%PF%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%PF86%\Inno Setup 7\ISCC.exe" set "ISCC=%PF86%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%LAP%\Programs\Inno Setup 7\ISCC.exe" set "ISCC=%LAP%\Programs\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%PF86%\Inno Setup 6\ISCC.exe" set "ISCC=%PF86%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%PF%\Inno Setup 6\ISCC.exe" set "ISCC=%PF%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LAP%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LAP%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"

if not defined ISCC goto :noiscc
echo  Using: "%ISCC%"
"%ISCC%" installer.iss
if errorlevel 1 goto :fail

echo.
echo  ================ STEP 3/3 : portable zip =====================
".venv\Scripts\python.exe" make_portable.py
if errorlevel 1 goto :fail

echo.
echo  ================================================================
echo   RELEASE OK - folder: %CD%\installer_out
echo   Runs on 64-bit Windows 10 (1809 or newer) and Windows 11.
echo   Users install nothing else - Python, Qt and Visual C++ are inside.
echo.
dir /b /o:-d installer_out
echo  ================================================================
if exist installer_out start "" "%CD%\installer_out"
goto :end

:noiscc
echo.
echo  [ERROR] Inno Setup not found (ISCC.exe).
echo          Install Inno Setup 7 (or 6), then run this file again:
echo          https://jrsoftware.org/isdl.php
goto :fail

:fail
echo.
echo  ================================================================
echo   RELEASE FAILED - read the messages above.
echo  ================================================================
:end
pause
endlocal
