# Kryteria akceptacji MVP 0.1.0

- Aplikacja uruchamia się na Windows 10/11 z Pythonem 3.12.
- Kamera dostarcza obraz albo aplikacja kończy się czytelnym błędem.
- Największa twarz jest oznaczona na podglądzie.
- Błąd położenia twarzy jest normalizowany do zakresu -1..1.
- Wyjściowe kąty nie przekraczają skonfigurowanych limitów.
- Zmiana prędkości jest ograniczona.
- Brak celu powoduje opóźniony powrót do neutralnej pozycji.
- Tryb symulacji nie wymaga ESP32.
- Twarz ekranowa mruga i patrzy w stronę celu.
- `pytest` przechodzi bez fizycznego sprzętu.
