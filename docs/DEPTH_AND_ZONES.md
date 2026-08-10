# Głębokość, układy współrzędnych i strefy

V3 rozdziela cztery przestrzenie: `NORMALIZED_IMAGE`, `CAMERA_ANGULAR`,
`RELATIVE_DEPTH` i `CALIBRATED_WORLD`. Bez pełnej kalibracji wynik nie jest opisywany
w metrach.

Głębokość ma klasy `VERY_NEAR`, `NEAR`, `MID`, `FAR`, `BACKGROUND`, `UNKNOWN`.
Bazowy fallback wykorzystuje pozorny rozmiar ramki i ma confidence ograniczony do
0.45. Jest jawnie oznaczony `apparent-size-relative-depth`. To przybliżenie zależy od
realnego rozmiaru obiektu i nie służy do bezpieczeństwa ani sterowania serwami.

Depth Anything V2 Small jest przewidziany jako opcjonalny provider względnej mapy
głębi. Warianty Base/Large/Giant nie są dopuszczone do planowanego zastosowania
komercyjnego, ponieważ ich wagi mają licencję CC-BY-NC-4.0.

Stałe strefy to `left`, `front`, `right`. Strefa `workspace-inferred` może powstać z
klastra laptop/monitor/klawiatura/mysz. Jest opisana jako inference z confidence 0.55,
a nie jako obserwowany fakt. Room Scan wykonuje sekwencję lewo–środek–prawo–środek
na poziomie Attention; fizyczne limity nadal narzuca MotionPlanner.
