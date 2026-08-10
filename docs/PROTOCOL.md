# Protokół PC ↔ ESP32 v2

USB Serial, 115200 baud, UTF-8, jeden obiekt JSON na linię. PC rozpoczyna od
`{"cmd":"hello","protocol":2}`. Firmware zwraca wersję, watchdog, stan enable/E-stop,
limity, neutral i inversion.

Każda następna komenda wymaga rosnącego `seq`. Stara lub brakująca sekwencja zwraca
`stale_or_missing_sequence`.

Komendy: `status`, `heartbeat`, `estop`, `reset_estop`, `disable`, `enable` oraz
`{"cmd":"pose","seq":7,"pan":90.0,"tilt":90.0}`.

`pose` jest odrzucane przy E-stopie lub wyłączonym ruchu. Firmware ponownie ogranicza
kąty, stosuje inversion i resetuje watchdog. `reset_estop` nie włącza ruchu. Timeout
750 ms wyłącza ruch i ustawia neutral.

Każda odpowiedź ma `ok`; przy błędzie także `error`. Możliwe błędy:
`invalid_json`, `incompatible_protocol`, `stale_or_missing_sequence`,
`estop_latched`, `motion_disabled`, `unknown_command`, `watchdog`.
