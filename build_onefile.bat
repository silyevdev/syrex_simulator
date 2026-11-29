@echo off
setlocal
cd /d "%~dp0"

REM ==========================================================================
REM  SYREX SIMULATE - SINGLE FILE build  (one .exe - handy for a quick test)
REM  Result:  dist\SYREX SIMULATE.exe
REM
REM  NOT meant for a public release: it unpacks itself into the TEMP folder on
REM  every start (slow) and antivirus tools flag such files more often.
REM  For a release use make_release.bat: Setup + portable zip, both made from
REM  the ordinary folder build (faster start, fewer false alarms).
REM  This file only switches the spec to one-file mode and then calls build.bat.
REM ==========================================================================

set "SYREX_ONEFILE=1"
echo.
echo  [onefile] the spec will build ONE exe: dist\SYREX SIMULATE.exe
call build.bat
endlocal
