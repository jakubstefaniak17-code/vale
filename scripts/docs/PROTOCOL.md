# Protokół komunikacji PC ↔ ESP32

Transport: USB Serial, 115200 baud, UTF-8, jedna wiadomość JSON na linię.

## Komendy

### Pozycja

`{"cmd":"pose","pan":90.0,"tilt":90.0}`

### Stop

`{"cmd":"stop"}`

## Odpowiedzi

- `{"ok":true}` — komenda przyjęta,
- `{"ok":false,"error":"invalid_json"}`,
- `{"ok":false,"error":"unknown_command"}`,
- `{"ok":false,"error":"watchdog"}`.
