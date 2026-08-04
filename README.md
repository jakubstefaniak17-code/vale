# VALE — fizyczny asystent AI z osobowością

VALE 0.1.1 to działający MVP warstwy ruchu i obrazu robota biurkowego: kamera USB, wykrywanie największej twarzy, bezpieczne wyznaczanie pan/tilt, płynne sterowanie, ESP32 przez USB, tryb symulacji oraz animowana twarz z kierunkiem spojrzenia i mruganiem.

## Stan projektu

Aktualna wersja obejmuje priorytety 1–8 w minimalnym, testowalnym zakresie. Nie zawiera jeszcze rozpoznawania mowy, modelu językowego, syntezy mowy ani pamięci.

## Wymagania

- Windows 10/11,
- Python 3.12 lub nowszy,
- kamera USB albo kamera laptopa,
- opcjonalnie: ESP32, dwa serwa i uchwyt pan–tilt.

## Najprostsze uruchomienie na Windows

Nie potrzebujesz PowerShella ani terminala.

1. Zainstaluj Python 3.12+ i podczas instalacji zaznacz `Add Python to PATH`.
2. Otwórz folder projektu.
3. Uruchom dwuklikiem `SETUP_VALE.bat`.
4. Poczekaj, aż pojawi się komunikat `INSTALACJA ZAKONCZONA POMYSLNIE`.
5. Uruchom dwuklikiem `START_VALE_SIMULATION.bat`.

Pierwsza instalacja pobiera zależności Pythona, więc wymaga połączenia z internetem. Kolejne uruchomienia nie instalują ich ponownie.

## Co pokaże symulacja

Aplikacja otworzy trzy okna:

- `VALE Camera` — obraz z kamery i ramka największej wykrytej twarzy,
- `VALE Face` — ekranowa twarz z mruganiem i kierunkiem spojrzenia,
- `VALE Motion Simulation` — wizualizacja wirtualnego wychylenia głowy.

Jeżeli kamera nie jest dostępna, symulacja przechodzi do bezpiecznego widoku `CAMERA OFFLINE`, zamiast wyłączać aplikację.

Klawisze:

- `Q` lub `Esc` — zakończenie,
- `E` — awaryjne zatrzymanie ruchu.

## Sprawdzenie instalacji

Uruchom dwuklikiem `VERIFY_VALE.bat`. Skrypt wykonuje:

1. test komponentów bez kamery i ESP32,
2. komplet testów pytest,
3. kontrolę kodu Ruff.

Sam test komponentów można uruchomić poleceniem:

```text
.venv\Scripts\vale-self-test.exe
```

## Symulacja kalibracji

Uruchom `CALIBRATE_VALE_SIMULATION.bat`. Strzałki zmieniają położenie osi, `C` wraca do pozycji neutralnej, `E` wysyła awaryjny stop, a `Q` kończy.

## Uruchomienie ręczne

Po wykonaniu instalacji:

```text
.venv\Scripts\vale.exe --simulation
```

Plik wideo można podać zamiast kamery:

```text
.venv\Scripts\vale.exe --simulation --video test.mp4
```

## Tryb sprzętowy

1. Wgraj firmware z `firmware/esp32` przez PlatformIO albo Arduino IDE.
2. Sprawdź piny, limity mechaniczne i zewnętrzne zasilanie serw.
3. Ustal port COM w Menedżerze urządzeń.
4. Uruchom:

```text
.venv\Scripts\vale.exe --hardware --port COM4
```

Nie podłączaj dwóch serw SG90/MG90S bezpośrednio do zasilania płytki ESP32 bez potwierdzenia wydajności prądowej. Użyj osobnego, stabilnego zasilania 5 V i połącz masy zasilacza oraz ESP32.

## Konfiguracja

Limity, kierunki osi, martwe strefy, szybkość, przyspieszenie i port znajdują się w `config/default.yaml`. Przed pierwszym ruchem fizycznego mechanizmu ustaw bardzo wąskie zakresy i poszerzaj je dopiero po kalibracji.

## Najważniejsze pliki

- `src/vale/motion/tracker.py` — logika bezpiecznego śledzenia,
- `src/vale/behavior/orchestrator.py` — centralny przepływ MVP,
- `src/vale/vision/face_detector.py` — wykrywanie największej twarzy,
- `src/vale/face/display.py` — ekran twarzy i mruganie,
- `src/vale/hardware/serial_servo.py` — komunikacja z ESP32,
- `src/vale/app/self_test.py` — test instalacji bez sprzętu,
- `config/default.yaml` — kalibracja i limity,
- `firmware/esp32/vale_servo_controller/` — firmware kontrolera ruchu.

Szczegóły znajdują się w `ARCHITECTURE.md`, `HARDWARE.md`, `ROADMAP.md`, `TASKS.md`, `DECISIONS.md` i `docs/VERIFICATION.md`.
