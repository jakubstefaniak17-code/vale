@echo off
setlocal
cd /d "%~dp0.."

echo ============================================================
echo   VALE V3 - lekkie lokalne modele sceny
echo ============================================================
echo.
echo Ten instalator pobiera tylko modele MediaPipe dla CPU.
echo Ciezkie modele Grounding DINO, SAM 2, Depth Anything,
echo Florence-2 i SmolVLM2 pozostaja wylaczone.
echo Szczegoly licencji: docs\MODEL_LICENSES.md
echo.
if not defined VALE_CHAINED pause

where curl.exe >nul 2>nul
if errorlevel 1 (
  echo BLAD: Windows curl.exe nie jest dostepny.
  echo Zaktualizuj Windows albo pobierz modele recznie wedlug dokumentacji.
  if not defined VALE_CHAINED pause
  exit /b 1
)

if not exist "models\scene" mkdir "models\scene"

if not exist "models\scene\efficientdet_lite0.tflite" (
  echo Pobieranie EfficientDet-Lite0...
  curl.exe -fL --retry 3 --output "models\scene\efficientdet_lite0.tflite" "https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite"
  if errorlevel 1 goto :download_error
) else (
  echo EfficientDet-Lite0 jest juz zainstalowany.
)
certutil -hashfile "models\scene\efficientdet_lite0.tflite" SHA256 | find /i "0720bf247bd76e6594ea28fa9c6f7c5242be774818997dbbeffc4da460c723bb" >nul
if errorlevel 1 goto :hash_error

if not exist "models\scene\face_landmarker.task" (
  echo Pobieranie Face Landmarker z blendshapes...
  curl.exe -fL --retry 3 --output "models\scene\face_landmarker.task" "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
  if errorlevel 1 goto :download_error
) else (
  echo Face Landmarker jest juz zainstalowany.
)
certutil -hashfile "models\scene\face_landmarker.task" SHA256 | find /i "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff" >nul
if errorlevel 1 goto :hash_error

echo.
echo INSTALACJA MODELI SCENY ZAKONCZONA POMYSLNIE.
echo Detekcja obiektow uruchomi sie automatycznie przy kolejnym starcie VALE.
echo Obiekty i ostrozne sygnaly mimiczne uruchomia sie automatycznie.
if not defined VALE_CHAINED pause
exit /b 0

:download_error
echo.
echo BLAD POBIERANIA. Niekompletny plik zostanie usuniety.
if exist "models\scene\efficientdet_lite0.tflite" del /q "models\scene\efficientdet_lite0.tflite"
if exist "models\scene\face_landmarker.task" del /q "models\scene\face_landmarker.task"
if not defined VALE_CHAINED pause
exit /b 1

:hash_error
echo.
echo BLAD: suma kontrolna modelu nie zgadza sie z przetestowana wersja.
if exist "models\scene\efficientdet_lite0.tflite" del /q "models\scene\efficientdet_lite0.tflite"
if exist "models\scene\face_landmarker.task" del /q "models\scene\face_landmarker.task"
if not defined VALE_CHAINED pause
exit /b 1
