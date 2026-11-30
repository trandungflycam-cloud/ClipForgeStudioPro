@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (echo Please install Python 3.11+ first.& pause & exit /b 1)
py -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (echo Dependency installation failed.& pause & exit /b 1)
py -m PyInstaller --noconfirm --clean --windowed --onefile --name ClipForgeStudioPro --icon assets\clipforge.ico --add-data "assets\clipforge.ico;assets" --add-data "assets\clipforge.png;assets" main.py
if errorlevel 1 (echo Build failed.& pause & exit /b 1)
echo Built dist\ClipForgeStudioPro.exe
pause
