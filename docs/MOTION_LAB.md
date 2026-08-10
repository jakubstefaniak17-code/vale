# VALE Motion & Perception Lab V0

> W wersji 0.4.0 jedno okno jest Human Understanding Lab V2. Dolny inspector pokazuje
> observation, action, inference, behavior i event timeline. Funkcje V0/V1 pozostają.

> W wersji 0.3.0 to samo okno działa jako Human Perception Lab V1. Wszystkie funkcje
> V0 pozostają dostępne, a dodatkowe overlay i skróty opisuje
> `docs/HUMAN_PERCEPTION.md`.

Motion Lab bada, kiedy ruch głowy wygląda jak uwaga, a nie automatyczne śledzenie
kamerą. Korzysta z docelowych warstw Vision, Attention, Motion i Actuator.

## Pipeline

`CameraVisionWorker → FaceDetector → FaceObservation → AttentionController →
HeadTrackingController → MotionCommand → SimulatorActuator → Digital Twin`

Percepcja raportuje położenie twarzy. Attention decyduje, czy warto poruszyć głową.
Kontroler wyznacza desired pose, a planner realizuje actual pose z limitami prędkości,
przyspieszenia i mechaniki.

## Instalacja i start na Windows

1. Uruchom `1_INSTALUJ_VALE.bat` i wybierz opcję 1.
2. W tym samym instalatorze wybierz opcję 3 i zaakceptuj Creative Live! Cam.
3. Uruchom `2_URUCHOM_VALE.bat`.

Ręcznie: `.venv\Scripts\vale-motion-lab.exe --camera 1`. Brak kamery nie zamyka
aplikacji. Obraz ani wideo nie są zapisywane.

Diagnostyka: `.venv\Scripts\python.exe tools\camera_probe.py --max-index 8 --preview`.
Narzędzie sprawdza DirectShow i Media Foundation oraz podaje indeks, rozdzielczość
i raportowany FPS. Wybór jest lokalny w `.vale-camera-index`.

## Obsługa

- `V` — RAW / VALE tracking.
- `R` — start/stop telemetrii CSV.
- `S` — zapis do `config/profiles/desk.yaml`.
- `D` — reset parametrów.
- `P` — privacy: kamera jest faktycznie zwalniana.
- `E` lub czerwony przycisk — emergency stop / wznowienie.
- `Q` / `Esc` — zamknięcie i zwolnienie kamery.
- `1` — FACE overlay.
- `2` — POSE overlay.
- `3` — HANDS overlay.
- `4` — EVENTS overlay.

Suwaki sterują deadzone X/Y, gain PAN/TILT, smoothing, maksymalną prędkością,
przyspieszeniem i opóźnieniem powrotu do neutral.

## Telemetria i ograniczenia

CSV w `data/sessions/` zawiera tylko geometrię, stany, desired/actual pose, velocity
i acceleration. Replay odtwarza sygnał targetu. Metryki obejmują ruchy/min,
amplitudę, zmiany kierunku, deadzone ratio, błąd, maksima, utraty i jitter score.

Haar nie identyfikuje osoby i może tracić profil. Digital twin jest modelem 2.5D,
nie CAD. Adapter ESP32 pozostaje bez sprzężenia zwrotnego do czasu budowy mechaniki.
