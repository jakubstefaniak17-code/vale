# Zadania

## DONE

- [x] Utworzenie i publikacja repozytorium GitHub.
- [x] Struktura pakietu i centralna konfiguracja YAML.
- [x] Kamera USB i odporna obsługa błędu otwarcia.
- [x] Wykrywanie największej twarzy.
- [x] Wykrywanie twarzy frontalnej, obu profili i lekkiego pochylenia.
- [x] Interaktywny wybór kamery USB z lokalnym zapisem ustawienia.
- [x] Normalizacja przesunięcia względem środka obrazu.
- [x] Martwa strefa i wygładzanie wejścia.
- [x] Limity prędkości, przyspieszenia i mechaniczne osi.
- [x] Tryb symulacji bez ESP32.
- [x] Adapter portu szeregowego.
- [x] Firmware ESP32 z watchdogiem i ponownym ograniczeniem kątów.
- [x] Prosta twarz, źrenice i mruganie.
- [x] Narzędzie bezpiecznej kalibracji ręcznej.
- [x] Testy jednostkowe logiki śledzenia.
- [x] GitHub Actions dla Windows/Python 3.12.
- [x] Uruchamianie instalacji, symulacji i testów plikami `.bat`.
- [x] Samodzielny test instalacji bez kamery, GUI i ESP32.
- [x] Pierwsze uruchomienie symulacji na komputerze właściciela.

## IN PROGRESS

- [ ] Walidacja wielokierunkowego detektora na Creative Live!Cam.
- [ ] Weryfikacja pierwszego przebiegu GitHub Actions.
- [ ] Test na fizycznym ESP32 i mechanizmie pan–tilt.
- [ ] Kalibracja rzeczywistych limitów oraz kierunków osi.
- [ ] Test zachowania po odłączeniu USB podczas ruchu.

## TODO

- [ ] Jawny automat stanów zachowania.
- [ ] Stabilizacja celu między kolejnymi detekcjami.
- [ ] Dokładniejszy detektor DNN jako wymienny provider.
- [ ] Tryb prywatności kamera/mikrofon.
- [ ] Więcej stanów i animacji twarzy.
- [ ] STT, LLM i TTS po ustabilizowaniu ruchu.

## BLOCKED

Brak zadań zablokowanych programowo. Walidacja ruchu fizycznego wymaga złożonego sprzętu.
