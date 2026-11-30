@echo off
setlocal EnableExtensions
cd /d "%~dp0"
where py >nul 2>nul || (echo Python 3.11+ is required to BUILD. & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo FFmpeg is required to BUILD. Install it and add to PATH. & pause & exit /b 1)
where ffprobe >nul 2>nul || (echo ffprobe is required to BUILD. & pause & exit /b 1)
py -m pip install -r requirements.txt pyinstaller || (pause & exit /b 1)
if not exist bin mkdir bin
for /f "delims=" %%i in ('where ffmpeg') do if not exist "bin\ffmpeg.exe" copy /y "%%i" "bin\ffmpeg.exe" >nul
for /f "delims=" %%i in ('where ffprobe') do if not exist "bin\ffprobe.exe" copy /y "%%i" "bin\ffprobe.exe" >nul
py -m PyInstaller --noconfirm --clean --windowed --onedir --name ClipForgeStudioPro --icon assets\clipforge.ico --add-data "assets\clipforge.ico;assets" --add-data "assets\clipforge.png;assets" --add-binary "bin\ffmpeg.exe;bin" --add-binary "bin\ffprobe.exe;bin" main.py
if errorlevel 1 (echo Build failed & pause & exit /b 1)
echo.
echo READY: dist\ClipForgeStudioPro\ClipForgeStudioPro.exe
echo Copy the WHOLE dist\ClipForgeStudioPro folder to another Windows computer.
pause
