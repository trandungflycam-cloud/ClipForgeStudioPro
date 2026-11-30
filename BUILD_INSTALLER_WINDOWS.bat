@echo off
setlocal
cd /d "%~dp0"
call BUILD_PORTABLE_WINDOWS.bat || exit /b 1
set "NSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not exist "%NSIS%" set "NSIS=%ProgramFiles%\NSIS\makensis.exe"
if not exist "%NSIS%" (echo Install NSIS first & exit /b 1)
"%NSIS%" installer.nsi || exit /b 1
exit /b 0
