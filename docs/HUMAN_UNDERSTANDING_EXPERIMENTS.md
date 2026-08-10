# Human Understanding V2 — testy akceptacyjne w pokoju

Przed testem uruchom `1_INSTALUJ_VALE.bat` (opcja 1), w razie potrzeby wybierz kamerę
(opcja 3), a następnie włącz `2_URUCHOM_VALE.bat`. Nie włączaj zapisu datasetu. Telemetrię CSV można
włączyć klawiszem `R`; nie zawiera obrazu.

## Formularz wyniku

| Pole | Wynik |
|---|---|
| Scenariusz | |
| OBSERVED | |
| RECOGNIZED ACTION | |
| INFERENCE | |
| BEHAVIOR | |
| ATTENTION | |
| Confidence | |
| Latency | |
| False positives | |

## Scenariusze

1. Siedź nieruchomo przez 30 s. Oczekiwane: SITTING/IDLE, niska novelty, IGNORE.
2. Pracuj przy komputerze. Oczekiwane: desk motion lub UNKNOWN, zwykle IGNORE.
3. Przesuwaj myszkę. Mały ruch dłoni nie powinien powodować ruchu głowy.
4. Pisz na klawiaturze. Sprawdź brak fałszywego wave/pointing.
5. Wstań. Oczekiwane: STANDING_UP, USER_STOOD_UP, FOLLOW_PERSON.
6. Odejdź i wyjdź z kadru. Oczekiwane: walking, PERSON_LEFT, zamknięcie epizodu.
7. Wróć. Oczekiwane: USER_RETURNED, REACQUIRE_PERSON, oczy przed głową.
8. Usiądź. Oczekiwane: SITTING_DOWN i USER_SAT_DOWN.
9. Napij się z kubka. Bez VLM oczekuj HAND_TO_MOUTH/POSSIBLE, nie pewnego faktu.
10. Użyj telefonu. Dopuszczalne UNKNOWN; nie wymuszaj klasyfikacji.
11. Pomachaj. Oczekiwane: USER_WAVED, ACKNOWLEDGE_WAVE, spojrzenie na dłoń.
12. Wskaż coś. Oczekiwane: USER_POINTED i LOOK_AT_GESTURE.
13. Przeciągnij się. Dopuszczalne STRETCHING przy czytelnej symetrii albo UNKNOWN.
14. Pochyl się. Oczekiwane OBSERVED LEANING; reakcja zależy od novelty.
15. Wykonaj nietypowy duży ruch. CURIOUS_LOOK tylko przy wysokiej novelty.
16. Powtórz zwykły ruch dziesięć razy. Reaction suppression powinno rosnąć.
17. Wyjdź i wróć co najmniej trzy razy. Sprawdź epizody i routine candidate.
18. Włącz Privacy. Obraz, skeleton, state, timeline i bufory muszą zniknąć.
19. Wciśnij Emergency Stop podczas wave. Ruch musi zostać zatrzymany.
20. Uruchom bez modeli VLM. Wszystkie funkcje V1/V2 poza semantic vision działają.

Zapisz screenshot panelu dla przypadków 5, 7, 11, 16 i 17. Progi należy dostrajać
na podstawie serii prób, nie pojedynczej obserwacji.
