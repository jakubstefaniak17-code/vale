# Scene & World Understanding — eksperymenty V3

## Testy automatyczne

Zestaw syntetyczny sprawdza IoU, utrzymanie ID, timeout `LOST`, kąty kamery, relacje
grafu, strefy, promień wskazywania, czasowe potwierdzenie interakcji, wygładzanie
sygnałów mimicznych, schemat SQLite bez obrazów, semantic fallback, scheduler, budżet
VRAM, privacy clear, behavior intents i Attention target.

Wynik implementacji: 115 testów przeszło, Ruff bez błędów, mypy strict bez błędów.
Wynik CI z PR jest źródłem prawdy po publikacji gałęzi.

Benchmark samego rdzenia (16 obiektów, depth fallback + tracker + pełny graf, 1500
aktualizacji) na komputerze projektu: średnia 7.969 ms, p95 12.148 ms, 125.5 aktualizacji/s,
0.418 MB peak pamięci śledzonej przez `tracemalloc`. Pomiar nie obejmuje inferencji
EfficientDet i pokazuje koszt logiki V3 nad wynikami providera.

Benchmark lokalnie pobranych providerów MediaPipe (640×480, 30 rozgrzanych iteracji):
EfficientDet-Lite0 CPU średnio 68.210 ms, p95 121.885 ms, 14.66 FPS; Face Landmarker
na pustej klatce średnio 4.581 ms, p95 6.105 ms. Pomiar Face Landmarker na pustej klatce
nie zastępuje testu z realną twarzą, ale potwierdza poprawne ładowanie pakietu i fallback.

## Procedura testu z kamerą

1. Uruchom `SETUP_VALE_SCENE_AI.bat`, potem `START_VALE_SIMULATION.bat`.
2. Połóż osobno kubek, butelkę, książkę, telefon i laptop; zanotuj stabilność ID.
3. Zasłoń obiekt na 0.5 s i odsłoń; ID nie powinno natychmiast się zmienić.
4. Wskaż obiekt wyprostowanym palcem; sprawdź promień i krótki zwrot uwagi.
5. Dotknij i przesuń kubek; zdarzenie powinno wymagać więcej niż jednej klatki.
6. Przełącz `P`; obiekty, graf i bufory powinny zniknąć, kamera się zatrzymać.
7. Sprawdź klawisze `1..9` i czy interfejs pozostaje płynny.

## Kryteria wydajności

- priorytetem pozostaje płynność kamery, śledzenia twarzy i motion pipeline;
- p95 lekkiej ścieżki sceny ma być poniżej okresu inferencji (200 ms przy 5 Hz);
- wzrost RAM należy mierzyć po 5 minutach, a nie tylko po starcie;
- każdy ciężki provider testuje się osobno, z cold/warm latency i peak VRAM;
- brak modelu, wyjątek providera i odłączenie kamery nie mogą zatrzymać GUI.

Ciężkie benchmarki nie są deklarowane jako wykonane, dopóki odpowiednie wagi nie są
lokalnie zainstalowane. Dzięki temu dokumentacja nie przedstawia estymacji jako pomiaru.
