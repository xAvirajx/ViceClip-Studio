@echo off
title Viral Clipping Studio 4.0
cd /d "%~dp0"
set "PYTHONUTF8=1"

echo =====================================================================
echo  Viral Clipping Studio 4.0 - Desktop Native Launcher
echo =====================================================================
echo.

set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if exist "%VENV_PY%" (
    echo [LAUNCHER] Starting Viral Clipping Studio via .venv Python...
    start "" "%VENV_PY%" "scripts\tray_launcher.py"
) else (
    echo [LAUNCHER] .venv not found, starting via system Python...
    start "" python "scripts\tray_launcher.py"
)

echo [LAUNCHER] Desktop System Tray active. Opening dashboard...
timeout /t 2 /nobreak >nul
exit
