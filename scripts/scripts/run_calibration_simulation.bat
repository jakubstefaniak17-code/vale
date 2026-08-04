@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - symulacja kalibracji

if not exist ".venv\Scripts\vale-calibrate.exe" (
    echo VALE nie jest jeszcze zainstalowany. Uruchamiam instalacje...
    call "scripts\setup_windows.bat"
    if errorlevel 1 exit /b 1
)

".venv\Scripts\vale-calibrate.exe" --simulation
exit /b %ERRORLEVEL%
