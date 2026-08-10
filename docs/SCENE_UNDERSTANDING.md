# VALE Scene & World Understanding Lab V3

Wersja 0.5.0 rozszerza działający Human Understanding Lab V2 o lokalne rozumienie
otoczenia. System wykrywa i śledzi obiekty, buduje graf sceny, rozpoznaje relacje
przestrzenne, wiąże ruch dłoni z obiektami i zapisuje wyłącznie metadane do SQLite.

Przepływ ma postać:

`kamera -> provider -> ObjectTracker -> głębokość względna -> strefy -> SceneGraph
-> interakcje/zmiany/wskazywanie -> SceneBehaviorPolicy -> Attention -> MotionPlanner`.

`SceneBehaviorPolicy` nie importuje ani nie tworzy `MotionCommand`. Awaryjne zatrzymanie
i prywatność dominują nad każdą reakcją. Prywatność czyści tracki, harmonogram,
interakcje, sygnały mimiczne i detektor zmian.

## Tryby pracy

- Bez modeli sceny: V2 działa bez zmian, panel sceny pokazuje provider `disabled`.
- EfficientDet-Lite0: podstawowe klasy COCO są wykrywane lokalnie na CPU.
- Providery zaawansowane: domyślnie wyłączone, ładowane tylko dla konkretnego zdarzenia.
- Symulacja/testy: syntetyczne detekcje pozwalają testować cały World Model bez kamery.

Klawisze `1..9`: twarz, poza, dłonie, obiekty, głębokość, segmentacja, relacje,
wskazywanie i obserwowalne sygnały mimiczne. Gwiazdka przy głębokości oznacza wartość
względną/przybliżoną, nigdy odległość w metrach.

Instalacja lekkich modeli: dwuklik `1_INSTALUJ_VALE.bat` i opcja 1. Lista modeli i warunki
użycia są w `docs/MODEL_LICENSES.md`.

![Syntetyczny zrzut kontrolny GUI V3](assets/v3-scene-world-understanding-demo.png)

Zrzut jest deterministyczną wizualizacją syntetycznej sceny do kontroli układu GUI;
nie przedstawia wyników z prawdziwej kamery ani benchmarku dokładności detektora.
