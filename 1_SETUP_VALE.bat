@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title VALE 0.6 - Setup

:menu
cls
echo.
echo ============================================================
echo                  VALE 0.6 - SETUP
echo ============================================================
echo.
echo   1. Recommended setup
echo      Core, camera, perception and scene models.
echo.
echo   2. Recommended Local AI bundle
echo      Depth, Grounding DINO and SmolVLM (NVIDIA, optional).
echo.
echo   3. Select camera
echo.
echo   4. Check installation
echo.
echo   0. Close
echo.
choice /c 12340 /n /m "Choose 1, 2, 3, 4 or 0: "
if errorlevel 5 exit /b 0
if errorlevel 4 goto :check
if errorlevel 3 goto :camera
if errorlevel 2 goto :local_ai
if errorlevel 1 goto :recommended

:recommended
set "VALE_CHAINED=1"
call "scripts\setup_windows.bat"
if errorlevel 1 goto :failed
call "scripts\setup_scene_ai.bat"
if errorlevel 1 goto :failed
set "VALE_CHAINED="
echo.
echo VALE CORE READY.
choice /c YN /n /m "Install recommended Local AI bundle now? [Y/N]: "
if errorlevel 2 goto :done
call "scripts\setup_local_ai.bat" all
goto :done

:local_ai
call "scripts\setup_local_ai.bat" all
goto :return

:camera
call "scripts\select_camera.bat"
goto :return

:check
call "scripts\check_installation.bat"
goto :return

:done
echo.
echo ============================================================
echo                      VALE READY
echo ============================================================
echo Run: 2_START_VALE.bat
pause
exit /b 0

:failed
set "VALE_CHAINED="
echo.
echo SETUP FAILED. Save a screenshot of the full message above.
pause
exit /b 1

:return
echo.
pause
goto :menu
