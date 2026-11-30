@echo off
setlocal
cd /d "%~dp0"
call BUILD_PORTABLE_WINDOWS.bat
if not exist "dist\ClipForgeStudioPro\ClipForgeStudioPro.exe" (echo EXE not found & pause & exit /b 1)
set "NSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not exist "%NSIS%" set "NSIS=%ProgramFiles%\NSIS\makensis.exe"
if not exist "%NSIS%" (echo Please install NSIS from https://nsis.sourceforge.io/ then rerun. & pause & exit /b 1)
"%NSIS%" installer.nsi
if errorlevel 1 (echo Installer build failed & pause & exit /b 1)
echo READY: ClipForgeStudioPro_Setup_1.0.exe
pause
