@echo off
cd /d "%~dp0"
call BUILD_PORTABLE_WINDOWS.bat
exit /b %errorlevel%
