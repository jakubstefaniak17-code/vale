# Changelog

## 0.2.0 — 2026-08-07

- Jedno okno Motion Lab, mechaniczny digital twin i live tuning.
- RAW/VALE, attention, histereza, stability delay i lost-target hold.
- Desired/actual pose, velocity/acceleration limits i emergency stop.
- Eyes-first/head-second, camera probe, profile, CSV, replay i metryki.

## 0.1.2 — 2026-08-04

- zastąpiono pojedynczy frontalny detektor lekkim detektorem wielokierunkowym,
- dodano alternatywną kaskadę frontalną,
- dodano wykrywanie profilu prawego i lewego,
- dodano wykrywanie twarzy lekko pochylonej w obu kierunkach,
- dodano wyrównanie histogramu dla trudniejszego oświetlenia,
- dodano etykietę źródła detekcji na podglądzie kamery,
- dodano interaktywny wybór kamery przez `SELECT_VALE_CAMERA.bat`,
- dodano lokalny, ignorowany przez Git zapis wybranego indeksu kamery,
- dodano próbę kilku backendów kamery na Windows i krótki czas rozgrzewania urządzenia,
- rozszerzono testy do 20 przypadków.

## 0.1.1 — 2026-08-04

- uporządkowano repozytorium po publikacji,
- usunięto pomocniczą instrukcję wgrywania projektu,
- dodano uruchamianie instalacji, symulacji i testów przez pliki `.bat`,
- dodano `vale-self-test` działający bez kamery, okien GUI i ESP32,
- rozdzielono generowanie obrazu twarzy od wyświetlania okna,
- dodano test renderera twarzy i pełnego self-testu,
- zaktualizowano README, roadmapę i status zadań.

## 0.1.0 — 2026-08-03

- utworzono fundament repozytorium VALE,
- dodano kamerę USB i wykrywanie największej twarzy,
- dodano bezpieczny tracker pan/tilt,
- dodano symulator ruchu głowy i kontroler ESP32 przez USB,
- dodano prostą animowaną twarz z mruganiem,
- dodano firmware z watchdogiem,
- dodano ręczne narzędzie kalibracji pan/tilt,
- dodano testy, linting i CI,
- dodano dokumentację pierwszego MVP,
- potwierdzono 11 testów jednostkowych i integracyjnych; logika trackera ma 100% pokrycia.
