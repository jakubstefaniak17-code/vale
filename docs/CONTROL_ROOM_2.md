# VALE Control Room 2.0

> Dokument historyczny dla 0.8.1. Aktualny produkt 0.9 opisują
> `docs/CONTROL_ROOM.md` i `docs/PRODUCT_INTEGRATION_V090.md`. Frame-dependent
> interpolacja oraz per-joint mikroruch opisane niżej zostały usunięte.

Control Room 2.0 jest domyślnym interfejsem VALE 0.8.1. Główny ekran łączy scenę
Digital Twin z rozmową, ale nie eksponuje ściany telemetrii. Szczegóły pozostają w
drawerze `STATE & TRACE` oraz w zakładce `SYSTEM`.

## Architektura czasu rzeczywistego

1. Python Runtime wybiera `SocialIntent`, `BodyPose`, `FaceState` i `GazeTarget`.
2. SSE dostarcza wolniejszy stan kognitywny i zdarzenia.
3. MJPEG dostarcza kamerę niezależnie od snapshotu stanu.
4. Przeglądarka interpoluje target pose, gaze, powieki i mikroruch w każdej klatce.
5. Ten sam renderer twarzy zasila Digital Twin i pełnoekranowy Face Display.

Frontend nie wybiera osobowości ani intencji. Biblioteka póz jest wyłącznie warstwą
wykonawczą targetu pochodzącego z runtime.

## Zmierzone wartości

Pomiar referencyjny starego Control Room 0.8: około 22,5 snapshotu runtime/s,
5–6 aktualizacji GUI/s, kamera odświeżana przez UI 4 razy/s, snapshot około 2,7 KB.

Control Room 2.0: animacja lokalna działa z częstotliwością odświeżania ekranu
(144 fps na ekranie testowym), strumień kamery ma target 25 fps, źródło osiągnęło
22,5 fps, stan kognitywny 4 zdarzenia/s, update UI 0,14 ms, a snapshot około 3 KB.
Po usunięciu ponownego kodowania tej samej klatki obciążenie procesu spadło z 33,25%
do 20,73% całej maszyny w porównywalnym pięciosekundowym pomiarze; użycie GPU przez
ten proces pozostało niewykrywalne w `nvidia-smi`. Zakładka `SYSTEM` pokazuje wartości
z bieżącej sesji i nie udaje brakujących pomiarów.

## Uruchomienie

Na Windows uruchom `2_START_VALE.bat`. Aplikacja otworzy adres
`http://127.0.0.1:8765`. PowerShell nie jest potrzebny.

## Ograniczenia

- Digital Twin jest wysokiej jakości renderem 2.5D, nie pełnym modelem CAD/IK.
- Tempo źródła kamery zależy od urządzenia i pracy detektora; target streamu to 25 fps.
- Fizyczne serwa nadal wymagają kalibracji, limitów i osobnej akceptacji hardware.
- Jakość STT, TTS i LLM zależy od lokalnie zainstalowanych modeli/providerów.

## Zrzuty

- `assets/v081-live.png`
- `assets/v081-simulation.png`
- `assets/v081-face-only.png`
- `assets/v081-character.png`
- `assets/v081-system.png`
