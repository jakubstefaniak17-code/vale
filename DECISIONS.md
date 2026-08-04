# Dziennik decyzji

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
