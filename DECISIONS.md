# Dziennik decyzji

## ADR-026: jeden ExpressionPlan jest kontraktem obecności

Body, ekran, gaze, brwi, powieki, mowa i faza tury nie są już niezależnymi efektami.
PresenceEngine wybiera semantykę, a `ExpressionPlanner` tworzy jeden plan wykonywany
przez twarz, ruch i rozmowę.

## ADR-027: ruch zależy od czasu, nie od FPS

Silnik używa delta-time i wewnętrznego kroku 240 Hz. Velocity, acceleration i jerk są
ograniczone per styl. Usunięto osobne sinusoidy z J1–J4; stillness jest stanem, nie
brakiem renderowania.

## ADR-028: oficjalny URDF jest źródłem geometrii

Wymiary i początki osi RoArm-M2-S pochodzą z repozytorium Waveshare `roarm_ws`.
Mocowanie DFR1262 i offset kamery pozostają jawną aproksymacją do czasu finalnego CAD.

## ADR-029: inicjatywa jest ograniczonym prawem, nie automatycznym engagement

Inicjatywa wymaga dodatniego marginesu wartości nad kosztem przerwania. Privacy,
quiet i suppression są twardymi bramkami; cooldown i budżet sesji zapobiegają
natarczywości. `NO_RESPONSE` pozostaje pełnoprawną decyzją.

## ADR-030: Control Room ma dwa poziomy produktu

LIVE pokazuje model i rozmowę. LAB skupia scenariusze, motion test i charakter.
SYSTEM przechowuje providery i telemetrię. Minimalny rozmiar informacji operacyjnej
to 11 px; tożsamością jest czerwony odwrócony trójkąt VALE.

## ADR-021: Control Room jest klientem stanu, nie właścicielem robota

GUI otrzymuje serializowalny RuntimeSnapshot przez lokalne API/SSE. EventBus ma
ograniczone kolejki. Character i Scenario Lab wysyłają zdarzenia do runtime, ale nie
sterują twarzą lub actuatorami bezpośrednio.

## ADR-022: SocialIntent przed ekspresją

Presence Engine najpierw wybiera intencję, a następnie BehaviorPlan. Observer zapisuje
jawne dane systemowe i kody bramek bez prób pokazywania chain-of-thought. `NO_RESPONSE`
jest prawidłowym wynikiem.

## ADR-023: działający system przed pełną lokalnością

Lokalny Qwen pozostaje domyślny, ale LLM ma również opcjonalny provider chmurowy.
Brak klucza lub modelu powoduje degraded mode. Obraz nie trafia do cloud LLM, a klucze
pozostają wyłącznie w ignorowanym `.env`.

## ADR-024: audio nie blokuje rozmowy tekstowej

LLM jest ładowany jako pierwszy, po czym worker natychmiast przyjmuje tekst. Ciężkie
STT i TTS rozgrzewają się w osobnym wątku. Kamera, audio, tekst i UI nie mogą wzajemnie
blokować głównego loopu.

## ADR-025: semantyczny RoArm przed pełnym IK

0.8 definiuje BodyPose, ArmPose J1–J4 i orientację ekranu, ale nie deklaruje gotowego
sterownika fizycznego RoArm-M2-S. LLM nie generuje joint angles. Fizyczny actuator
zostanie dodany za Motion Plannerem i Safety Limits.

## ADR-013: względna głębokość bez fałszywych metrów

Bez kalibracji V3 zapisuje wyłącznie klasy względne i źródło estymacji. Układ świata
jest niedostępny, dopóki kamera, FOV i orientacja pan/tilt nie zostaną skalibrowane.

## ADR-014: ciężkie modele są leniwe i zdarzeniowe

Grounding DINO, SAM 2, Depth Anything, Florence-2 i SmolVLM2 nie należą do bazowej
instalacji. Manager nie pozwala przekroczyć budżetu 3200 MB VRAM.

## ADR-015: sygnały mimiczne nie są emocjami

V3 przechowuje wyłącznie obserwowalne cues i przybliżone AU. Nie ma stanów typu
`USER_HAPPY` lub `USER_SAD`; decyzje społeczne są krótkie, filtrowane i nie kopiują mimiki.

## ADR-016: pamięć sceny nie przechowuje obrazów

SQLite zawiera metadane obiektów, relacji i zdarzeń. Prywatność czyści wszystkie bufory
wizualne i zatrzymuje inferencję przed zapisaniem aktualizacji.

## ADR-012: perception i understanding są osobnymi warstwami

V1 mierzy geometrię; V2 interpretuje sekwencje. Observation, Action, Inference i
Learned Pattern mają jawny poziom oraz źródło. UNKNOWN jest prawidłowym wynikiem.

## ADR-013: lekki temporalny baseline przed siecią neuronową

Pierwszy backend używa znormalizowanych cech szkieletu i reguł temporalnych. Nie
dodano PyTorch/ONNX bez danych i benchmarku jakości. Provider pozostaje wymienny.

## ADR-014: eventy, epizody i bounded World Model

Stan nie jest historią. Zmiany tworzą deduplikowane eventy, eventy budują epizody,
a World Model ma okna immediate/recent/session i maksymalnie 512 eventów.

## ADR-015: BehaviorIntent zamiast AI do MotionCommand

Behavior Engine może wybrać IGNORE i uwzględnia cooldown/habituację. Intent trafia
do Attention; tylko istniejący tracker/planner tworzy bezpieczny MotionCommand.

## ADR-016: local-first, event-driven semantic vision

VLM jest opcjonalny, nie ogląda streamu, działa w osobnym workerze i zwraca
walidowany schemat. SmolVLM2/Transformers mają Apache 2.0, ale ciężkich zależności
nie dodano do instalacji domyślnej. Remote AI wymaga przyszłej zgody Product Ownera.

## ADR-017: routines bez online deep learningu

Rutyny powstają ze statystyk zdarzeń/epizodów i mają neutralne nazwy pattern-N.
SQLite przechowuje tylko metadane; personal dataset jest jawnie opt-in.

## ADR-018: obraz jest ulotny

Nie zapisujemy obrazu. VLM może mieć maksymalnie osiem klatek w RAM. Privacy czyści
camera, perception, understanding, pending work i ring buffer. Wszystkie pamięci są
ograniczone.

## ADR-011: osobny HumanObservation i lokalna percepcja temporalna

- `FaceObservation` pozostaje małym kontraktem V0; ciało opisuje osobny
  `HumanObservation` z jawnie rozdzielonymi współrzędnymi normalized image i world.
- `HumanPoseProvider` jest wymienny. V1 używa lokalnych MediaPipe Tasks 0.10.31:
  Pose Landmarker Lite oraz Hand Landmarker. Apache 2.0 jest zgodne z projektem
  proprietary; Ultralytics/YOLO nie zostało dodane.
- Pose i dłonie działają w osobnym latest-frame workerze. Historia przechowuje
  2,5 sekundy geometrii, nigdy obrazu.
- `ActivityInterpreter` używa kątów stawów, prędkości, zmian skali, histerezy,
  minimalnego czasu i confidence. Stan trwa, event jest emitowany tylko przy zmianie.
- Zabroniona jest ścieżka AI/CV → serwo. Wszystkie cele przechodzą przez istniejący
  Attention, tracker, planner i niezmieniony `MotionCommand`.
- `person_id` jest wyłącznie stabilnym ID tracku w sesji. Nie ma face recognition,
  embeddings ani identyfikacji biometrycznej.
- Klatki, zdjęcia i wideo nie są zapisywane ani wysyłane. Telemetria zawiera tylko
  geometrię pochodną i zdarzenia semantyczne.
- `SceneUnderstandingProvider` jest tylko przyszłym protokołem i nie należy do pętli
  sterowania.

## ADR-008: Motion Lab V0

- Zachowujemy Python/OpenCV; bez silnika 3D i nowego ciężkiego GUI.
- Attention oddziela widzenie od decyzji o ruchu.
- Desired pose należy do trackera, actual pose do Plannera/Actuatora.
- Simulator i ESP32 używają MotionCommand; Vision nie steruje serwami wprost.
- Nie zapisujemy obrazu, tylko geometrię. Privacy faktycznie zwalnia kamerę.
- Nie usunięto zagnieżdżonej kopii repo w `scripts/` bez osobnej zgody.

## ADR-001: Python 3.12 i pakiet `src`

Wybrano Python 3.12, typowanie i układ `src`, aby ograniczyć przypadkowe importy z katalogu roboczego i ułatwić testowanie.

## ADR-002: Arduino C++ dla pierwszego firmware

Arduino C++ skraca drogę do działającego prototypu z `ESP32Servo` i `ArduinoJson`. Przejście do ESP-IDF pozostaje możliwe po potwierdzeniu sprzętu produkcyjnego.

## ADR-003: dwustopniowe zabezpieczenie zakresu

Kąty są ograniczane zarówno w aplikacji, jak i na ESP32. Błąd lub utrata komunikacji po stronie Windows nie może bezpośrednio wysłać serw poza skonfigurowany zakres.

## ADR-004: OpenCV Haar w MVP

Haar Cascade jest dostępny bez pobierania dodatkowego modelu i pozwala szybko przetestować cały przepływ. Interfejs detektora zostanie później zastąpiony dokładniejszym, nadal wymiennym providerem.

## ADR-005: brak chmury w MVP

Pierwszy etap nie wysyła obrazu, dźwięku ani danych użytkownika do usług zewnętrznych. Integracje sieciowe wymagają osobnej decyzji Product Ownera.

## ADR-006: uruchamianie przez pliki BAT na Windows

Podstawowa ścieżka użytkownika nie wymaga PowerShella ani ręcznego wpisywania poleceń.
W głównym katalogu znajdują się dokładnie trzy ponumerowane wejścia:
`1_INSTALUJ_VALE.bat`, `2_URUCHOM_VALE.bat` i `3_SPRAWDZ_VALE.bat`. Instalacja
podstawowa, wybór kamery oraz opcjonalne Local AI są zebrane w jednym menu, a skrypty
techniczne pozostają ukryte w katalogu `scripts`.

## ADR-007: renderowanie twarzy niezależne od okna

`RobotFaceDisplay.draw()` generuje obraz jako tablicę NumPy, a `render()` jedynie przekazuje go do OpenCV. Umożliwia to testowanie w CI bez monitora oraz późniejsze wysyłanie tego samego obrazu na fizyczny ekran robota.

## ADR-008: samodzielny test instalacji

Polecenie `vale-self-test` sprawdza konfigurację, zależności, detektor twarzy, tracker, symulator, kamerę zastępczą, twarz i wizualizator bez używania kamery, ESP32 i okien GUI. Pozwala szybko oddzielić błąd instalacji od problemu sprzętowego.

## ADR-009: wielokierunkowy detektor Haar przed przejściem na DNN

Po pierwszym teście użytkownika pojedyncza kaskada frontalna została rozszerzona o alternatywną kaskadę frontalną, oba profile oraz dwa lekko obrócone warianty obrazu. Rozwiązanie nie dodaje dużych modeli ani nowych zależności, pozostaje szybkie na CPU i poprawia działanie przy obrocie głowy. Dokładniejszy detektor DNN pozostaje wymiennym, późniejszym providerem.

## ADR-010: lokalny wybór kamery poza konfiguracją śledzoną przez Git

Wybrany indeks kamery jest zapisywany w `.vale-camera-index`, który znajduje się w `.gitignore`. Dzięki temu użytkownik może wybrać Creative Live!Cam bez modyfikowania `config/default.yaml` i bez tworzenia zmian widocznych w GitHub Desktop. Argument `--camera` nadal ma najwyższy priorytet.
# ADR-019: jedna kanoniczna ścieżka percepcja–ruch w 0.6.0

- `python -m vale` jest jedyną normalną aplikacją użytkownika.
- V3.1, Social Presence i Attention kończą się w jednym Motion Plannerze.
- Simulator i ESP32 są wymiennymi końcówkami tego samego finalnego MotionCommand.
- E-stop jest zatrzaskowy, reset nie oznacza enable, reconnect zawsze wyłącza ruch.
- Firmware v2 wymaga sekwencji, heartbeat i watchdog 750 ms; ponownie ogranicza kąty.
- Hobby serwo ma tylko pozycję zadaną i estymowaną, bez deklaracji closed-loop.
- Sprzęt startuje z SAFE_BENCH_TEST lub świadomie zapisanego profilu kalibracji.
- Conversation V4 może konsumować tylko metadata-only ConversationContextPacket.

## ADR-020: lokalna rozmowa nigdy nie steruje silnikami bezpośrednio

- Qwen3-4B Q4_K_M wybrano po benchmarku względem Qwen3-1.7B Q8_0: jest wolniejszy,
  ale mniej halucynuje i lepiej rozumie polski kontekst sceny.
- LLM zwraca tylko zamknięty `CognitiveResponse`; ID i confidence są sprawdzane względem
  `UnifiedWorldState`, a nieznane pola powodują fail-closed.
- `NonverbalBehaviorPlanner` tłumaczy semantykę na `FaceIntent` i `HeadGestureIntent`.
  Gest głowy jest wyłącznie desired `HeadPose` i przechodzi przez istniejący MotionPlanner.
- Rozmowa, STT i TTS są lokalne. Brak modelu daje jawny fallback bez zatrzymania
  percepcji i motion.
- Pamięć LLM jest domyślnie niepotwierdzona i sesyjna; surowy dialog, obraz i audio nie są
  zapisywane. Pełna Privacy czyści bufory i blokuje model oraz pamięć.
