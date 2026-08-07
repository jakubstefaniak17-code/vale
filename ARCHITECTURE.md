# Architektura VALE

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
