# Uruchomienie symulacji VALE na Windows

## Pierwsza instalacja

1. Zainstaluj Python 3.12 lub nowszy.
2. Podczas instalacji zaznacz `Add Python to PATH`.
3. Otwórz folder sklonowanego repozytorium `vale`.
4. Uruchom `SETUP_VALE.bat`.
5. Poczekaj na komunikat o pomyślnym zakończeniu instalacji.

## Uruchomienie

Uruchom `START_VALE_SIMULATION.bat`.

Powinny otworzyć się trzy okna: kamera, twarz VALE i symulator ruchu. Usiądź przed kamerą i poruszaj głową na boki. Ramka powinna wskazać największą twarz, źrenice powinny podążać w jej kierunku, a symulator ruchu powinien pokazywać zmianę pan i tilt.

## Sterowanie

- `Q` lub `Esc` — zakończenie,
- `E` — awaryjny stop.

## Diagnostyka

Uruchom `VERIFY_VALE.bat`. Jeżeli pojawi się błąd, zrób zrzut całego okna i zachowaj komunikat od pierwszej czerwonej linii.

## Typowe problemy

### Windows nie pozwala uruchomić pliku BAT

Kliknij plik prawym przyciskiem i wybierz `Uruchom`. Jeżeli pojawi się SmartScreen, wybierz `Więcej informacji`, a następnie `Uruchom mimo to`. Pliki BAT znajdują się w repozytorium i można sprawdzić ich treść w Notatniku.

### Nie znaleziono Pythona

Zainstaluj Python 3.12+ i zaznacz `Add Python to PATH`, a następnie zamknij i ponownie otwórz folder.

### Kamera jest zajęta

Zamknij aplikacje korzystające z kamery, na przykład Teams, Zoom, Discord albo przeglądarkę. Następnie uruchom symulację ponownie.

### Pojawia się CAMERA OFFLINE

Program działa, ale nie mógł otworzyć kamery. Najpierw zamknij inne aplikacje korzystające z kamery. Jeżeli masz kilka kamer, później można zmienić `camera_index` w `config/default.yaml` z `0` na `1`.
