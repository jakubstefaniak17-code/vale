# Architektura VALE

## Zasady

Aplikacja komputerowa jest źródłem decyzji wysokiego poziomu, a ESP32 jest bezpiecznym wykonawcą ruchu. Warstwa sprzętowa jest wymienna. Ten sam orkiestrator może sterować kontrolerem szeregowym albo symulatorem.

## Przepływ danych MVP

`CameraSource -> HaarFaceDetector -> FaceTracker -> HeadController`

Równolegle wynik śledzenia trafia do `RobotFaceDisplay`. Tylko `ValeOrchestrator` koordynuje kamerę, ekran i ruch, dzięki czemu moduły nie walczą o serwa.

## Moduły

- `vision`: źródła obrazu i detektory,
- `motion`: przeliczenie błędu obrazu na bezpieczny ruch,
- `hardware`: adapter ESP32 oraz symulator,
- `face`: animacja ekranu,
- `behavior`: orkiestracja stanów i priorytetów,
- `common`: konfiguracja i wspólne modele.

Foldery `audio`, `conversation`, `personality`, `memory` i `providers` są przygotowane pod kolejne etapy, lecz obecnie nie zawierają logiki produkcyjnej.

## Stabilność ruchu

Tracker wykorzystuje martwą strefę, filtr wykładniczy, limit prędkości, limit przyspieszenia, limity osi oraz opóźniony powrót do pozycji neutralnej. Firmware ponownie ogranicza kąty i posiada watchdog komunikacji. Główna pętla respektuje `target_fps`, aby nie obciążać niepotrzebnie procesora i zachować przewidywalne tempo aktualizacji.

## Planowane rozszerzenie stanów

Następna wersja wydzieli jawny automat stanów: `IDLE`, `SEARCHING_FOR_FACE`, `TRACKING`, `PRIVACY`, `ERROR`. Późniejsze etapy dodadzą `LISTENING`, `THINKING` i `SPEAKING`.

## Weryfikacja bez sprzętu

`vale-self-test` uruchamia deterministyczny przepływ kontroli konfiguracji, zależności, detektora, trackera, kontrolera symulowanego, kamery zastępczej, renderera twarzy i wizualizatora. Generowanie obrazu twarzy jest oddzielone od `cv2.imshow`, dzięki czemu działa również w CI bez fizycznego ekranu.
