@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title VALE 0.8 - Setup

:menu
cls
echo.
echo ============================================================
echo                  VALE 0.8 - SETUP
echo ============================================================
echo.
echo   1. Recommended setup
echo      Core, camera, perception, scene and local conversation.
echo.
echo   2. Repair / install local conversation bundle
echo      Qwen3 4B, Polish STT and Polish voice.
echo.
echo   3. Optional vision Local AI bundle
echo      Depth, Grounding DINO and SmolVLM (NVIDIA).
echo.
echo   4. Select camera
echo.
echo   5. Check installation
echo.
echo   0. Close
echo.
choice /c 123450 /n /m "Choose 1, 2, 3, 4, 5 or 0: "
if errorlevel 6 exit /b 0
if errorlevel 5 goto :check
if errorlevel 4 goto :camera
if errorlevel 3 goto :local_ai
if errorlevel 2 goto :conversation
if errorlevel 1 goto :recommended

:recommended
set "VALE_CHAINED=1"
call "scripts\setup_windows.bat"
if errorlevel 1 goto :failed
call "scripts\setup_scene_ai.bat"
if errorlevel 1 goto :failed
call "scripts\setup_conversation_ai.bat"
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

:conversation
call "scripts\setup_conversation_ai.bat"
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
