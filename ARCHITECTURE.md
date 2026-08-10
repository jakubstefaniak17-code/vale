# Architektura VALE

## Scene & World Understanding V3

Pakiet `vale.scene` jest lokalną warstwą nad V2. Providery tworzą obserwacje, tracker
nadaje stabilne ID, pipeline buduje strefy/graf/interakcje/zmiany, a SQLite zapisuje
wyłącznie metadane. `SceneBehaviorPolicy -> SceneAttentionAdapter` jest jedynym wyjściem
do istniejącego Attention. Pakiet sceny nie zależy od sterowników sprzętu ani
`MotionCommand`. `LocalModelManager` kontroluje leniwe modele w budżecie RAM/VRAM.

## Human Understanding Lab V2 (0.4.0)

`Perception V1 → TemporalActionRecognizer → SemanticEventEngine → EpisodeBuilder →`
`HumanWorldModel → Novelty/SocialSalience/RoutineMiner → BehaviorEngine →`
`BehaviorAttentionAdapter → AttentionController → HeadTrackingController →`
`MotionPlanner → MotionCommand`.

Understanding działa w osobnym latest-state workerze 10 Hz. Semantic vision ma
oddzielny event-driven worker i RAM-only buffer. Eventy, epizody, World Model oraz
routines mają bounded memory. Błąd dowolnej warstwy poznawczej daje UNKNOWN lub
IGNORE i nie omija istniejącego planera bezpieczeństwa.

## Human Perception Lab V1 (0.3.0)

Przepływ:

`CameraSource → HumanPerceptionWorker → HumanPoseProvider → PersonTracker →`
`HumanObservation → HumanMotionHistory → ActivityInterpreter → HumanState/HumanEvents →`
`HumanAttentionSelector → AttentionController → HeadTrackingController → MotionPlanner →`
`MotionCommand → SimulatorActuator / ESP32`

`CameraVisionWorker` i face tracking V0 działają równolegle. Twarz jest pierwszym
punktem uwagi, torso lub środek ciała podtrzymuje cel po utracie twarzy, a istotna
dłoń staje się krótkim celem głównie dla oczu. Percepcja człowieka nie importuje
aktuatora i nie tworzy `MotionCommand`.

Pakiet `vale.perception` zawiera jawne modele współrzędnych obrazu i świata,
wymienny provider MediaPipe, tracking sesyjny, ograniczoną historię geometrii,
interpreter temporalny, event bus, wybór celu uwagi i overlay. Worker przechowuje
wyłącznie najnowszą klatkę; stara oczekująca klatka jest zastępowana i liczona jako
dropped frame.

Awaria MediaPipe jest granicą fail-safe: worker raportuje błąd, ale pętla V0 nadal
używa detektora twarzy. Privacy czyści bieżący track, historię, zdarzenia i pending
frame. Emergency Stop jest obsługiwany dopiero w warstwie aktuatora/plannera i ma
absolutny priorytet nad wszystkimi zdarzeniami AI.

## Motion & Perception Lab V0 (0.2.0)

Przepływ: CameraVisionWorker → detector → FaceObservation → AttentionController →
HeadTrackingController → MotionCommand → Actuator. Simulator i przyszły ESP32
implementują ten sam kontrakt. MotionPlanner jest właścicielem actual pose i wymusza
velocity, acceleration oraz software limits. Kamera/detekcja pracują poza pętlą UI.

## Zasady

Aplikacja komputerowa jest źródłem decyzji wysokiego poziomu, a ESP32 jest bezpiecznym wykonawcą ruchu. Warstwa sprzętowa jest wymienna. Ten sam orkiestrator może sterować kontrolerem szeregowym albo symulatorem.

## Przepływ danych MVP

`CameraSource -> MultiViewHaarFaceDetector -> FaceTracker -> HeadController`

Równolegle wynik śledzenia trafia do `RobotFaceDisplay`. Tylko `ValeOrchestrator` koordynuje kamerę, ekran i ruch, dzięki czemu moduły nie walczą o serwa.

## Moduły

- `vision`: źródła obrazu, lokalny wybór kamery i detektory wielokierunkowe,
- `motion`: przeliczenie błędu obrazu na bezpieczny ruch,
- `hardware`: adapter ESP32 oraz symulator,
- `face`: animacja ekranu,
- `behavior`: orkiestracja stanów i priorytetów,
- `common`: konfiguracja i wspólne modele.

Foldery `audio`, `conversation`, `personality`, `memory` i `providers` są przygotowane pod kolejne etapy, lecz obecnie nie zawierają logiki produkcyjnej.

## Detekcja wielokierunkowa

Detektor wykonuje szybki przebieg frontalny, następnie alternatywny frontalny, profile w obu kierunkach oraz warianty obrazu obrócone o około 20 stopni. Dodatkowe przebiegi są uruchamiane dopiero po braku detekcji frontalnej, aby zachować niskie obciążenie CPU. Każdy wynik jest przeliczany z powrotem na współrzędne oryginalnej klatki.

Wybrany indeks kamery jest przechowywany lokalnie w `.vale-camera-index`; argument `--camera` może go jednorazowo nadpisać. Na Windows `CameraSource` kolejno próbuje DirectShow, Media Foundation i automatyczny backend OpenCV.

## Stabilność ruchu

Tracker wykorzystuje martwą strefę, filtr wykładniczy, limit prędkości, limit przyspieszenia, limity osi oraz opóźniony powrót do pozycji neutralnej. Firmware ponownie ogranicza kąty i posiada watchdog komunikacji. Główna pętla respektuje `target_fps`, aby nie obciążać niepotrzebnie procesora i zachować przewidywalne tempo aktualizacji.

## Planowane rozszerzenie stanów

Następna wersja wydzieli jawny automat stanów: `IDLE`, `SEARCHING_FOR_FACE`, `TRACKING`, `PRIVACY`, `ERROR`. Późniejsze etapy dodadzą `LISTENING`, `THINKING` i `SPEAKING`.

## Weryfikacja bez sprzętu

`vale-self-test` uruchamia deterministyczny przepływ kontroli konfiguracji, zależności, detektora, trackera, kontrolera symulowanego, kamery zastępczej, renderera twarzy i wizualizatora. Generowanie obrazu twarzy jest oddzielone od `cv2.imshow`, dzięki czemu działa również w CI bez fizycznego ekranu.
