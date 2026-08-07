# Eksperymenty Motion Lab

Każdy test wykonaj w RAW i VALE, najlepiej z telemetrią (`R`). Zapisz profil,
oświetlenie, odległość i subiektywny charakter ruchu.

| Test | Procedura | Oczekiwany wynik | Wynik / uwagi |
|---|---|---|---|
| Static | Siedź nieruchomo | Po ustawieniu brak mikrokorekt | |
| Small movement | Przesuń głowę o kilka cm | Oczy reagują, głowa prawie nie | |
| Large movement | Przesuń się wyraźnie w bok | Jeden płynny PAN | |
| Vertical movement | Wstań lub pochyl się | Płynny TILT | |
| Walk across | Przejdź przez kadr | Spokojny ciągły ruch | |
| Leave frame | Wyjdź z kadru | Hold, potem neutral return | |
| Return | Wróć do kadru | Stabilizacja i jeden ruch | |
| Detection jitter | Zasłoń twarz / pogorsz światło | Brak kopiowania błędów | |
| RAW vs VALE | Powtórz ruch | VALE spokojniejszy i celowy | |

Porównaj movements/min, amplitudę, direction changes/min, deadzone ratio, absolute
error, maksymalne velocity/acceleration, utraty targetu i jitter score. Dobre VALE
może mieć nieco większy błąd, ale powinno mieć wyraźnie mniej mikrokorekt.

Pierwsza macierz: deadzone X 0.08/0.12/0.18; stability delay 0.15/0.25/0.40 s;
velocity 30/45/60 deg/s; acceleration 70/110/160 deg/s²; gain PAN 14/22/30.
