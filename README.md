# VALE — fizyczny asystent AI z osobowością

Pierwszy działający MVP robota biurkowego: kamera USB, wykrywanie największej twarzy, bezpieczne wyznaczanie pan/tilt, płynne sterowanie, ESP32 przez USB, tryb symulacji oraz animowana twarz z kierunkiem spojrzenia i mruganiem.

## Stan projektu

Wersja `0.1.0` obejmuje priorytety 1–8 w minimalnym, testowalnym zakresie. Nie zawiera jeszcze rozpoznawania mowy, modelu językowego, syntezy mowy ani pamięci.

## Wymagania

- Windows 10/11
- Python 3.12+
- kamera USB lub kamera laptopa
- opcjonalnie ESP32, dwa serwa i uchwyt pan–tilt

## Instalacja na Windows

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\setup_windows.ps1
```

Ręcznie:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## Tryb symulacji

```powershell
.\.venv\Scripts\vale.exe --simulation
```

Aplikacja otworzy trzy okna: obraz z kamery, twarz VALE i wizualizację wychylenia głowy. Komendy serw będą zapisywane w logu zamiast wysyłania do ESP32. Gdy kamera jest niedostępna, tryb symulacji przechodzi do bezpiecznego stanu `CAMERA OFFLINE` zamiast kończyć program.

Materiał wideo można podać poleceniem `vale --simulation --video .\test.mp4`. Po dojściu do końca plik jest odtwarzany od początku.

Klawisze:

- `Q` lub `Esc` — zakończenie,
- `E` — awaryjne zatrzymanie ruchu.

## Bezpieczna kalibracja serw

Przed uruchomieniem śledzenia wykonaj ręczną kalibrację:

```powershell
.\.venv\Scripts\vale-calibrate.exe --port COM4
```

Strzałki przesuwają osie o 1°, `C` wraca do neutralnej pozycji, `E` wysyła awaryjny stop, a `Q` kończy. Narzędzie nigdy nie przekracza limitów z `config/default.yaml`. Można je sprawdzić bez sprzętu przez `--simulation`.

## Tryb sprzętowy

1. Wgraj firmware z `firmware/esp32` przez PlatformIO albo otwórz `vale_servo_controller/vale_servo_controller.ino` w Arduino IDE.
2. Sprawdź piny, limity mechaniczne i zewnętrzne zasilanie serw.
3. Ustal port COM w Menedżerze urządzeń.
4. Uruchom:

```powershell
.\.venv\Scripts\vale.exe --hardware --port COM4
```

Nie podłączaj dwóch serw SG90/MG90S bezpośrednio do 5 V z płytki ESP32. Użyj osobnego stabilnego zasilania 5 V i połącz masy zasilacza oraz ESP32.

## Konfiguracja

Wszystkie limity, kierunki osi, martwe strefy, szybkość, przyspieszenie i port znajdują się w `config/default.yaml`. Przed ruchem sprzętowym ustaw zakresy zachowawczo i zwiększaj je po kalibracji.

## Testy

```powershell
pytest
ruff check .
```

## Najważniejsze pliki

- `src/vale/motion/tracker.py` — logika bezpiecznego śledzenia,
- `src/vale/behavior/orchestrator.py` — centralny przepływ MVP,
- `src/vale/vision/face_detector.py` — wykrywanie największej twarzy,
- `src/vale/face/display.py` — ekran twarzy i mruganie,
- `src/vale/hardware/serial_servo.py` — komunikacja z ESP32,
- `config/default.yaml` — kalibracja i limity,
- `firmware/esp32/vale_servo_controller/` — firmware kontrolera ruchu.

Szczegóły: `ARCHITECTURE.md`, `HARDWARE.md`, `ROADMAP.md`, `TASKS.md` i `DECISIONS.md`.
