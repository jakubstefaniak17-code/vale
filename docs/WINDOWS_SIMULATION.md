# Uruchomienie symulacji VALE na Windows

## Pierwsza instalacja

1. Zainstaluj Python 3.12 lub nowszy.
2. Podczas instalacji zaznacz `Add Python to PATH`.
3. Otwórz folder sklonowanego repozytorium `vale`.
4. Uruchom `1_INSTALUJ_VALE.bat` i wybierz opcję 1.
5. Poczekaj na komunikat o pomyślnym zakończeniu instalacji.

## Wybór Creative Live!Cam

1. Zamknij Teams, Zoom, Discord, aplikację Aparat i karty przeglądarki używające kamery.
2. Uruchom `1_INSTALUJ_VALE.bat` i wybierz opcję 3.
3. Program pokaże kolejno obraz z wykrytych urządzeń.
4. Gdy zobaczysz obraz z Creative Live!Cam, naciśnij `Enter` albo `Y`.
5. `Spacja` albo `N` przechodzi do następnej kamery, a `Q` anuluje wybór.

Wybór zostaje zapisany lokalnie w `.vale-camera-index` i nie pojawia się jako zmiana w GitHub Desktop.

## Uruchomienie

Uruchom `2_URUCHOM_VALE.bat`.

Powinny otworzyć się trzy okna: kamera, twarz VALE i symulator ruchu. Usiądź przed kamerą i poruszaj głową na boki. Ramka powinna wskazać największą twarz, źrenice powinny podążać w jej kierunku, a symulator ruchu powinien pokazywać zmianę pan i tilt.

Przy obracaniu głowy etykieta nad ramką może zmieniać się między `frontal`, `frontal-alt2`, `profile-left`, `profile-right` i `tilted-20`. To pozwala sprawdzić, który wariant podtrzymuje detekcję.

## Sterowanie

- `Q` lub `Esc` — zakończenie,
- `E` — awaryjny stop.

## Diagnostyka

Uruchom `3_SPRAWDZ_VALE.bat`. Jeżeli pojawi się błąd, zrób zrzut całego okna i
zachowaj komunikat od pierwszej czerwonej linii.

## Typowe problemy

### Windows nie pozwala uruchomić pliku BAT

Kliknij plik prawym przyciskiem i wybierz `Uruchom`. Jeżeli pojawi się SmartScreen, wybierz `Więcej informacji`, a następnie `Uruchom mimo to`. Pliki BAT znajdują się w repozytorium i można sprawdzić ich treść w Notatniku.

### Nie znaleziono Pythona

Zainstaluj Python 3.12+ i zaznacz `Add Python to PATH`, a następnie ponownie uruchom
`1_INSTALUJ_VALE.bat` i wybierz opcję 1.

### Kamera jest zajęta

Zamknij aplikacje korzystające z kamery, na przykład Teams, Zoom, Discord albo przeglądarkę. Następnie ponownie uruchom selektor kamery.

### Pojawia się CAMERA OFFLINE

Program działa, ale nie mógł otworzyć zapisanego urządzenia. Uruchom ponownie
`1_INSTALUJ_VALE.bat` i wybierz opcję 3. Starsze kamery Creative mogą potrzebować
kilku chwil na pierwszą klatkę; VALE próbuje kilka backendów Windows i daje urządzeniu
krótki czas na rozgrzanie.
