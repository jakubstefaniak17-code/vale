# Sprzęt VALE MVP

## Komponenty

- komputer z Windows i Python 3.12,
- ESP32,
- 2 × SG90 lub MG90S,
- uchwyt pan–tilt,
- kamera USB,
- osobne zasilanie serw 5 V o odpowiedniej wydajności prądowej,
- wspólna masa zasilacza serw i ESP32.

## Firmware

Projekt zawiera `firmware/esp32/platformio.ini`. W katalogu `firmware/esp32` można wykonać:

```powershell
python -m pip install platformio
platformio run
platformio run --target upload
platformio device monitor
```

W Arduino IDE wymagane są biblioteki `ESP32Servo` oraz `ArduinoJson`.

## Domyślne piny

- pan: GPIO 18,
- tilt: GPIO 19.

Piny można zmienić w firmware. Nie wolno zasilać dwóch serw z pinu 5 V/3.3 V płytki bez potwierdzenia wydajności źródła.

## Kolejność bezpiecznego uruchomienia

1. Odłącz ramiona serw od mechanizmu.
2. Wgraj firmware.
3. Uruchom pozycję neutralną 90/90.
4. Zamontuj ramiona w neutralnym ustawieniu.
5. Ustaw bardzo wąskie limity w firmware i `config/default.yaml`.
6. Poszerzaj zakres po kilka stopni, obserwując kolizje.

## Protokół USB

Każda komenda to pojedynczy JSON zakończony znakiem nowej linii:

```json
{"cmd":"pose","pan":90.0,"tilt":90.0}
```

Awaryjne zatrzymanie:

```json
{"cmd":"stop"}
```

Po utracie prawidłowych komend przez 750 ms firmware wraca do pozycji bezpiecznej.
