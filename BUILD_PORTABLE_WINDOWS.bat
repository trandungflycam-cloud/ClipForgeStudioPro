@echo off
setlocal EnableExtensions
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3.11 required & exit /b 1)
python -m pip install -r requirements.txt pyinstaller || exit /b 1
if not exist assets mkdir assets
if not exist "assets\clipforge.ico" if exist "clipforge.ico" copy /y "clipforge.ico" "assets\clipforge.ico" >nul
if not exist "assets\clipforge.png" if exist "clipforge.png" copy /y "clipforge.png" "assets\clipforge.png" >nul
if not exist "assets\clipforge.ico" (echo Missing assets\clipforge.ico & exit /b 1)
if not exist "assets\clipforge.png" (echo Missing assets\clipforge.png & exit /b 1)
if not exist bin mkdir bin
if not exist "bin\ffmpeg.exe" for /f "delims=" %%i in ('where ffmpeg') do if not exist "bin\ffmpeg.exe" copy /y "%%i" "bin\ffmpeg.exe" >nul
if not exist "bin\ffprobe.exe" for /f "delims=" %%i in ('where ffprobe') do if not exist "bin\ffprobe.exe" copy /y "%%i" "bin\ffprobe.exe" >nul
"bin\ffmpeg.exe" -version >nul || exit /b 1
"bin\ffprobe.exe" -version >nul || exit /b 1
python -m PyInstaller --noconfirm --clean --windowed --onedir --name ClipForgeStudioPro --icon assets\clipforge.ico --add-data "assets\clipforge.ico;assets" --add-data "assets\clipforge.png;assets" --add-data "local_tools.py;." --add-binary "bin\ffmpeg.exe;bin" --add-binary "bin\ffprobe.exe;bin" main.py || exit /b 1
if not exist "dist\ClipForgeStudioPro\ClipForgeStudioPro.exe" exit /b 1
echo READY: dist\ClipForgeStudioPro\ClipForgeStudioPro.exe
exit /b 0
