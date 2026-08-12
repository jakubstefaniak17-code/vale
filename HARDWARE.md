# VALE 0.9 — model sprzętu i bezpieczne uruchomienie

## RoArm-M2-S i ekran VALE

Digital Twin używa wymiarów z oficjalnego URDF Waveshare `roarm_ws`:

- wysokość początku osi: 123,059 mm;
- wektor ramienia: 236,815 × 30,002 × 0 mm (długość 238,708 mm);
- wektor przedramienia: 2,906 × −215,990 × −0,667 mm (długość 216,011 mm);
- hierarchia osi: J1 base → J2 shoulder → J3 elbow → J4 end;
- ekran docelowy: DFRobot DFR1262, 6,67 cala, 2400 × 1080.

Obrys uchwytu ekranu, jego masa, środek ciężkości i offset kamery są obecnie
aproksymacją. Nie wolno traktować Digital Twin jako gotowego CAD lub gwarancji braku
kolizji. Przed fizycznym montażem wymagane są finalny CAD, pomiar obciążenia, limity
każdej osi i pełna procedura acceptance.

## Minimalne stanowisko

- ESP32 po USB do komputera;
- dwa nieobciążone serwa pan/tilt;
- właściwe zewnętrzne zasilanie serw 5 V o odpowiedniej wydajności;
- wspólna masa zasilacza serw i ESP32;
- fizyczny wyłącznik zasilania serw w zasięgu ręki.

Firmware domyślnie używa GPIO 18 (pan) i GPIO 19 (tilt). Przed podłączeniem sprawdź
swój model płytki. Nie zasilaj serw z pinu 5 V/3,3 V ESP32 ani z nieodpowiedniego
źródła USB. Najpierw testuj bez mechanicznego obciążenia i bez pełnej głowy.

## Kolejność

1. Otwórz `firmware/esp32/vale_servo_controller/vale_servo_controller.ino` i wpisz
   faktyczne piny, neutral, limity i odwrócenie osi.
2. Uruchom `tools/windows/BUILD_ESP32_FIRMWARE.bat`; wymagany wynik: `BUILD SUCCESS`.
3. Wgraj firmware na ESP32.
4. Uruchom `tools/windows/SERVO_CALIBRATION.bat`. Kreator wykonuje neutral i kroki
   tylko ±1°, nigdy automatyczny szeroki sweep.
5. Wpisz końcowe `pan_min/max/neutral/inverted` oraz odpowiedniki tilt. Powstanie
   `config/hardware_calibrated.yaml`.
6. Uruchom `3_START_VALE_HARDWARE.bat`. Preflight nie włącza ruchu. Dopiero dokładny
   tekst `ENABLE MOTION` uruchamia ten sam VALE co Digital Twin.

Bez pliku kalibracji launcher używa `SAFE_BENCH_TEST`: 87–93° i maks. 8°/s. To profil
startowy, a nie potwierdzone limity konkretnego mechanizmu.

## E-stop i watchdog

- `E` zatrzaskuje E-stop w aplikacji i firmware, wyłącza ruch i zadaje neutral.
- `X` resetuje zatrzask, ale ruch nadal pozostaje wyłączony.
- `M` jawnie włącza ruch.
- watchdog firmware ma 750 ms. Brak heartbeat/komend wyłącza ruch i ustawia neutral.
- reconnect nigdy nie włącza ruchu automatycznie.

Fizyczne odcięcie zasilania jest ostatecznym zabezpieczeniem i nie może być zastąpione
przez klawisz ani watchdog.

## Test utraty USB — pass/fail

1. Nieobciążone serwa, bezpieczny profil, fizyczne odcięcie zasilania gotowe.
2. Uruchom hardware, potwierdź neutral i maleńki ruch.
3. Podczas spokojnego ruchu odłącz USB.
4. Oczekiwane: w ciągu najwyżej 750 ms firmware wyłącza ruch i zadaje neutral;
   aplikacja pokazuje rozłączenie oraz `MOTION DISABLED`.
5. Podłącz USB ponownie. Oczekiwane: połączenie może wrócić, ale ruch pozostaje
   wyłączony do jawnego resetu/włączenia.

PASS: wszystkie punkty spełnione bez ruchu poza limitami. FAIL: dalszy ruch, brak
neutralu, automatyczne wznowienie albo komenda poza zakresem — odłącz zasilanie i nie
montuj mechanizmu.

## Stan akceptacji

Firmware kompiluje się i transport ma testy mock. Rzeczywiste piny, kierunki, neutral,
limity, moment i zachowanie konkretnego zasilania muszą zostać potwierdzone lokalnie:
`PHYSICAL ACCEPTANCE PENDING`.
