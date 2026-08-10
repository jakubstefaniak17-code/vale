# VALE Human Perception Lab V1

## Cel

V1 interpretuje lokalnie geometrię człowieka, nie tożsamość. System wykrywa szkielet
ciała i dłonie, utrzymuje stabilny track sesyjny, analizuje ostatnie 2,5 sekundy ruchu
i tworzy bieżący `HumanState` oraz jednorazowe `HumanEvents`.

## Backend

Windows/Python 3.12 używa MediaPipe Tasks 0.10.31, Pose Landmarker Lite oraz Hand
Landmarker. Modele są pobierane z oficjalnego Google MediaPipe Model Storage przez
`1_INSTALUJ_VALE.bat` (opcja 1). Licencja biblioteki to Apache 2.0. Inferencja działa lokalnie;
obrazy nie są wysyłane ani zapisywane.

Gdy biblioteka lub model jest niedostępny, GUI pokazuje `POSE FALLBACK V0`, a
dotychczasowy face tracking pozostaje aktywny.

## Model danych i prywatność

V2 nie zmienia kontraktu `HumanObservation` V1. Warstwa `vale.understanding`
otrzymuje jego sekwencje i stan szybkiego interpretera, ale nie przesuwa stabilnego
MediaPipe/tracking code. Brak action provider lub understanding nadal pozostawia
działający Human Perception Lab V1.

`HumanObservation` przechowuje jawne normalized image coordinates oraz osobny zbiór
world coordinates. `person_id` identyfikuje track w jednej sesji, nigdy osobę.
Telemetria przechowuje środek i skalę ciała, prędkość, stan, gest, salience i cel uwagi.
Nie zapisuje 33/478 landmarków w podstawowym CSV ani żadnych klatek.

Privacy (`P`) zwalnia kamerę, zatrzymuje nowe inference, usuwa pending frame, track,
historię i zdarzenia. Emergency Stop (`E`) działa niezależnie od percepcji.

## Interpretowane stany

- postawa: `STANDING`, `SIT_DOWN`, `SITTING`, `STAND_UP`, `CROUCHING`,
- ruch: `STATIONARY`, `MOVING`, `WALKING`,
- relacja z kamerą: `APPROACHING`, `MOVING_AWAY`,
- geometria: `LEANING`,
- zdarzenie: `SUDDEN_MOVEMENT`.

Sit/stand łączy kąty bioder i kolan, proporcje tułowia, pionową geometrię nóg,
minimalny czas i histerezę. Walking wymaga ruchu centroidu oraz ruchu nóg. Zmiana
skali jest sygnałem względnym — system nie raportuje metrów bez kalibracji/depth.

## Gesty

`LEFT_HAND_RAISED`, `RIGHT_HAND_RAISED`, `BOTH_HANDS_RAISED`, `WAVE_LEFT`,
`WAVE_RIGHT`, `POINTING_LEFT`, `POINTING_RIGHT`, `POINTING_FORWARD`.

Wave wymaga wielu zmian kierunku nadgarstka w oknie czasowym. Pointing korzysta z
kierunku wrist → index MCP → index tip oraz ułożenia pozostałych palców. Przy braku
pewności system wybiera `UNKNOWN_GESTURE` albo `NONE`.

## Uwaga i bezpieczny ruch

Hierarchia kotwicy: twarz/głowa → upper torso → body center. Istotny gest daje na
około 650 ms szybki cel dla oczu. Cel głowy jest tylko lekko przesuwany w stronę dłoni,
po czym wraca do twarzy. Żaden moduł perception nie tworzy `MotionCommand`.

## Wydajność

Worker używa pojedynczego slotu latest-frame. Jeśli nowa klatka nadejdzie podczas
inferencji, zastępuje starą i zwiększa `dropped inference frames`. GUI raportuje camera
FPS, pose FPS, osobne latency pose/hands, całe pipeline latency oraz drop count.

Referencyjny test 20 pustych klatek 640×480 na Windows/Python 3.12 po rozgrzaniu:
25,1 FPS przepustowości, średnio 20,0 ms Pose, 18,8 ms Hands i 39,8 ms całego
wywołania. Pierwsza zimna klatka zajęła około 70 ms. Aplikacja celowo ogranicza
inferencję do 12 Hz, zostawiając czas GUI i plannerowi. Rzeczywisty wynik należy
zanotować w scenariuszach na żywo, ponieważ zależy od CPU, obrazu i oświetlenia.

## Uruchomienie

1. `1_INSTALUJ_VALE.bat` — opcja 1
2. `1_INSTALUJ_VALE.bat` — opcja 3, jeśli trzeba zmienić kamerę
3. `2_URUCHOM_VALE.bat`

Overlay: `1` FACE, `2` POSE, `3` HANDS, `4` EVENTS. Pozostałe klawisze V0 działają
bez zmian.
