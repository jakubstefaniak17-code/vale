# VALE — Local AI & Social Presence Lab / robot biurkowy

## Zacznij tutaj — tylko 3 pliki

W głównym folderze są trzy ponumerowane przyciski. Nie trzeba otwierać terminala ani
wchodzić do katalogu `scripts`.

1. `1_INSTALUJ_VALE.bat` — pierwsza instalacja, wybór kamery i opcjonalne modele AI.
2. `2_URUCHOM_VALE.bat` — zwykłe uruchamianie programu.
3. `3_SPRAWDZ_VALE.bat` — kontrola instalacji, gdy coś nie działa.

Przy pierwszym uruchomieniu wybierz w instalatorze **opcję 1 — Instalacja zalecana**.
Pozostałe opcje są dodatkami i nie są potrzebne do normalnego działania VALE.

Wersja `0.5.1` dodaje V3.1: rzeczywistą lokalną głębię Depth Anything, zdarzeniowy
Grounding DINO, eksperymentalny SmolVLM2 z bezpiecznym `unknown`, zarządzanie VRAM
oraz bardziej naturalną uwagę z krótkim odwracaniem wzroku. Dodatkowe duże modele
znajdziesz w `1_INSTALUJ_VALE.bat` pod opcją 2, a ich stan sprawdzisz przez
`3_SPRAWDZ_VALE.bat`.
Szczegóły: `docs/LOCAL_AI_V31.md` i `docs/LOCAL_AI_BENCHMARKS.md`.

Wersja `0.5.0` dodaje V3: lokalne wykrywanie i stabilne śledzenie obiektów, względną
głębokość, strefy pokoju, graf sceny, interakcje człowiek–obiekt, cel wskazywania,
potwierdzane zmiany sceny, pamięć metadanych SQLite oraz ostrożne, obserwowalne sygnały
mimiczne. Cały działający pipeline V2 pozostaje dostępny, także bez modeli V3.

Opcja 1 w `1_INSTALUJ_VALE.bat` instaluje również lekkie modele sceny. Ciężkie modele
są domyślnie wyłączone. Dokumentacja: `docs/SCENE_UNDERSTANDING.md` i
`docs/MODEL_LICENSES.md`.

Wersja `0.4.0` dodaje temporalne rozpoznawanie czynności, zdarzenia semantyczne,
epizody, ograniczony World Model, novelty/social salience, routine candidates oraz
selektywny Behavior Engine. GUI rozdziela OBSERVATION, ACTION i INFERENCE. Zwykły
ruch przy biurku najczęściej kończy się prawidłową decyzją `IGNORE`.

V2 zachowuje całą percepcję V1 i bezpieczny motion pipeline. Action recognition,
World Model i routines działają lokalnie. VLM jest opcjonalny, event-driven i
domyślnie wyłączony. Dokumentacja: `docs/HUMAN_UNDERSTANDING.md`.

Wersja `0.3.0` rozszerza działający Motion Lab V0 o lokalną percepcję całego człowieka.
MediaPipe Pose + Hand Landmarker wykrywa szkielet, dłonie i względny ruch ciała, a
temporalny interpreter rozpoznaje postawę, chód, podejście/oddalenie oraz podstawowe
gesty. Obraz nie opuszcza komputera i nie jest zapisywany.

Najważniejsza zasada pozostaje bez zmian: percepcja nie steruje serwami. Przepływ
zawsze przechodzi przez Attention, HeadTrackingController, MotionPlanner i istniejący
`MotionCommand`. Brak modelu lub błąd inferencji automatycznie pozostawia działający
face tracking V0.

Wersja `0.2.0` dodała jedno okno z kamerą, diagnostyką twarzy, attention,
digital twin PAN/TILT, eyes-first/head-second, RAW/VALE, live tuning i telemetrią.
Uruchom `2_URUCHOM_VALE.bat`; instrukcja jest w `docs/MOTION_LAB.md`.

VALE 0.1.2 to działający MVP warstwy ruchu i obrazu robota biurkowego: kamera USB, wielokierunkowe wykrywanie twarzy, bezpieczne wyznaczanie pan/tilt, płynne sterowanie, ESP32 przez USB, tryb symulacji oraz animowana twarz z kierunkiem spojrzenia i mruganiem.

## Stan projektu

Aktualna wersja obejmuje lokalny Digital Twin V3 i pamięć metadanych sceny. Nie zawiera
jeszcze rozpoznawania mowy, chmurowego modelu językowego ani syntezy mowy.

## Wymagania

- Windows 10/11,
- Python 3.12 lub nowszy,
- kamera USB albo kamera laptopa,
- opcjonalnie: ESP32, dwa serwa i uchwyt pan–tilt.

## Najprostsze uruchomienie na Windows

Nie potrzebujesz PowerShella ani terminala.

1. Zainstaluj Python 3.12+ i podczas instalacji zaznacz `Add Python to PATH`.
2. Otwórz folder projektu.
3. Uruchom dwuklikiem `1_INSTALUJ_VALE.bat` i wybierz opcję 1.
4. Poczekaj, aż pojawi się komunikat `INSTALACJA ZAKONCZONA POMYSLNIE`.
5. Jeżeli masz kilka kamer, ponownie otwórz `1_INSTALUJ_VALE.bat` i wybierz opcję 3.
6. Uruchom dwuklikiem `2_URUCHOM_VALE.bat`.

Opcja 1 instalatora `1_INSTALUJ_VALE.bat` pobiera oficjalne modele MediaPipe do
`models/human/`.
Są to lokalne pliki wykonywane na komputerze; kamera nie łączy się z usługą chmurową.

Ten sam instalator pobiera lekkie modele do `models/scene/`.
Klawisze `1`–`9` przełączają warstwy V3. Klawisz `P` nadal natychmiast zatrzymuje
przetwarzanie wizualne i czyści bufory prywatności.

## Human Perception Lab V1

Na podglądzie można zobaczyć bounding box człowieka, szkielet, dłonie, stabilny
`person_id`, aktywność, gest, motion salience i punkt uwagi. Klawisze `1`–`4`
włączają i wyłączają warstwy FACE, POSE, HANDS i EVENTS.

Rozpoznawane stany i aktywności: `STANDING`, `SITTING`, `SIT_DOWN`, `STAND_UP`,
`STATIONARY`, `MOVING`, `WALKING`, `LEANING`, `APPROACHING`, `MOVING_AWAY`.
Gesty: podniesienie lewej/prawej/obu rąk, machanie lewą/prawą ręką oraz proste
wskazywanie w lewo, prawo i do przodu. Niepewny chód pozostaje `MOVING`, a nie
jest zgadywany jako `WALKING`.

Dokumentacja: `docs/HUMAN_PERCEPTION.md` i
`docs/HUMAN_PERCEPTION_EXPERIMENTS.md`.

Pierwsza instalacja pobiera zależności Pythona, więc wymaga połączenia z internetem. Kolejne uruchomienia nie instalują ich ponownie.

## Wybór kamery Creative Live!Cam

Uruchom `1_INSTALUJ_VALE.bat` i wybierz opcję 3. Program kolejno pokaże obraz z
dostępnych kamer.

- `Enter` albo `Y` — użyj aktualnie pokazanej kamery,
- `Spacja` albo `N` — przejdź do następnej kamery,
- `Q` albo `Esc` — anuluj.

Gdy zobaczysz obraz z Creative Live!Cam, naciśnij `Enter`. Numer urządzenia zostanie zapisany lokalnie w pliku `.vale-camera-index`. Plik jest ignorowany przez Git, więc wybór kamery nie zmienia repozytorium i pozostaje tylko na danym komputerze.

W razie potrzeby można nadal wymusić kamerę ręcznie:

```text
.venv\Scripts\vale.exe --simulation --camera 1
```

## Wielokierunkowe wykrywanie twarzy

Domyślny detektor `multiview_haar` działa etapowo:

1. szybkie wykrywanie frontalne,
2. alternatywne wykrywanie frontalne,
3. profil prawy,
4. profil lewy przez analizę odbitego obrazu,
5. twarz lekko pochylona o około `-20°` lub `+20°`.

Dzięki temu VALE nie wymaga już niemal idealnie frontalnego ustawienia twarzy. Na podglądzie kamery obok ramki pojawia się informacja, który wariant wykrył twarz, np. `frontal`, `profile-left`, `profile-right` albo `tilted-20`.

Jest to nadal lekki detektor oparty na kaskadach OpenCV. Skrajny profil, zasłonięta twarz albo bardzo słabe światło mogą nadal spowodować chwilową utratę celu. Dokładniejszy detektor DNN pozostaje następnym planowanym rozszerzeniem.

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

Uruchom dwuklikiem `3_SPRAWDZ_VALE.bat`. Skrypt wykonuje:

1. test komponentów bez kamery i ESP32,
2. kontrolę plików uruchomieniowych,
3. kontrolę opcjonalnych modeli Local AI i ich sum SHA256.

Sam test komponentów można uruchomić poleceniem:

```text
.venv\Scripts\vale-self-test.exe
```

## Symulacja kalibracji

Zaawansowaną kalibrację można uruchomić przez `scripts/run_calibration_simulation.bat`.
Strzałki zmieniają położenie osi, `C` wraca do pozycji neutralnej, `E` wysyła
awaryjny stop, a `Q` kończy.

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

Limity, kierunki osi, martwe strefy, szybkość, przyspieszenie i ustawienia detektora znajdują się w `config/default.yaml`. Przed pierwszym ruchem fizycznego mechanizmu ustaw bardzo wąskie zakresy i poszerzaj je dopiero po kalibracji.

## Najważniejsze pliki

- `src/vale/motion/tracker.py` — logika bezpiecznego śledzenia,
- `src/vale/behavior/orchestrator.py` — centralny przepływ MVP,
- `src/vale/vision/face_detector.py` — wielokierunkowe wykrywanie twarzy,
- `src/vale/vision/camera.py` — obsługa kamer i backendów Windows,
- `src/vale/app/camera_select.py` — interaktywny wybór kamery,
- `src/vale/face/display.py` — ekran twarzy i mruganie,
- `src/vale/hardware/serial_servo.py` — komunikacja z ESP32,
- `src/vale/app/self_test.py` — test instalacji bez sprzętu,
- `config/default.yaml` — kalibracja i limity,
- `firmware/esp32/vale_servo_controller/` — firmware kontrolera ruchu.

Szczegóły znajdują się w `ARCHITECTURE.md`, `HARDWARE.md`, `ROADMAP.md`, `TASKS.md`, `DECISIONS.md` i `docs/VERIFICATION.md`.
