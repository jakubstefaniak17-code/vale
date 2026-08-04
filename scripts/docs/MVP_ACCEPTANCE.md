# Kryteria akceptacji MVP 0.1.2

- Aplikacja uruchamia się na Windows 10/11 z Pythonem 3.12+.
- Kamera dostarcza obraz albo symulacja przechodzi do czytelnego stanu `CAMERA OFFLINE`.
- Użytkownik może wybrać kamerę USB z podglądu bez edycji YAML.
- Wybrany indeks kamery jest zapisywany lokalnie i nie zmienia repozytorium Git.
- Największa twarz jest oznaczona na podglądzie.
- Detektor sprawdza widok frontalny, oba profile i lekkie pochylenie.
- Źródło detekcji jest widoczne obok ramki na podglądzie kamery.
- Błąd położenia twarzy jest normalizowany do zakresu -1..1.
- Wyjściowe kąty nie przekraczają skonfigurowanych limitów.
- Zmiana prędkości jest ograniczona.
- Brak celu powoduje opóźniony powrót do neutralnej pozycji.
- Tryb symulacji nie wymaga ESP32.
- Twarz ekranowa mruga i patrzy w stronę celu.
- `vale-self-test`, `pytest` i Ruff przechodzą bez fizycznego sprzętu.
