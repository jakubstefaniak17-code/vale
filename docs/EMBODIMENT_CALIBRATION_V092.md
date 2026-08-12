# VALE v0.9.2 — Embodiment Calibration & Motion Lab

## Wynik etapu

v0.9.2 ustanawia jedną prawdę mechaniczną dla symulacji i przyszłego sterownika.
Cel uwagi jest punktem 3D w ramie `BASE`. `HeadPoseSolver` zamienia go na logiczne
kąty J1–J4, Forward Kinematics ponownie wylicza rzeczywistą pozę ekranu, a jedna
synchronizowana trajektoria quintic prowadzi model do rozwiązania.

To jest laboratorium kalibracyjne, nie automatyczna zgoda na ruch sprzętu.

## Audyt P0

Łańcuch transformacji:

```text
WORLD
  └─ BASE
      ├─ CAMERA
      └─ J1 → J2 → J3 → J4 → DISPLAY_MOUNT → DISPLAY_FACE
                                                └─ forward = local +Z

ATTENTION_TARGET jest punktem wyrażonym w BASE.
```

Naprawiono krytyczny błąd v0.9.1: `DISPLAY_MOUNT` nie wykonuje już `lookAt()` do
kamery widza Three.js. Stała macierz adaptera pochodzi z kontraktu
`VALE_HEAD_V01`; obrót widoku orbit nie zmienia pozycji ani orientacji robota.

## Trzy domeny kątów

| Oś | Logical → URDF | URDF → hardware JSON |
|---|---:|---:|
| J1 / base | `q` | `-q` |
| J2 / shoulder | `q` | `-q` |
| J3 / elbow | `q` | `q` |
| J4 / hand | `q` | `π - q` |

Konwersje w obie strony są osobną warstwą i mają test round-trip. Źródłem mapowania
jest oficjalny sterownik Waveshare ROS2:
`waveshareteam/roarm_ws_em0`, plik
`src/roarm_main/roarm_driver/roarm_driver/roarm_driver.py`, rewizja
`f06b2ed6c1ddc5b7690975fdbba84aab626a2229`.

Ważna korekta audytu: w aktualnym oficjalnym node nie występuje ogólne
`hand = J4 + π`, tylko dokładnie `hand = π - URDF_J4`; J1 i J2 również zmieniają
znak. Oficjalny firmware ma dla trybu wrist zakres 1.08–5.20 rad i centrum π.
Dlatego logiczne J4 VALE ma zakres około −117.94°…+118.12°, a logiczne 0° odpowiada
sprzętowemu centrum π.

Tryb głowy wymaga EoAT wrist (`{"T":1,"mode":1}`). Waveshare udostępnia także
`CMD_CONFIG_EOAT` (`T=2`) z `pos/ea/eb` dla wymiarów custom end effectora. VALE nie
wysyła tych komend automatycznie: `pos`, `ea` i `eb` pozostają `TBD` do finalnego CAD.

## Model głowy

`VALE_HEAD_V01` definiuje:

- interfejs J4/neck;
- stały transform `J4 → DISPLAY_MOUNT`;
- bezel i przednią szybę 171 × 83 × 16 mm;
- aktywny obszar DFR1262 162.56 × 74.46 mm;
- tylne housing 130 × 51 × 18 mm;
- `DISPLAY_FACE +Z` jako matematyczny kierunek patrzenia.

Wymiary panelu są producenta. Housing, adapter, masa i obciążenie pozostają
założeniami prototypu wymagającymi finalnego CAD, pomiarów i testu obciążenia.

## Home i neutral

- `MECHANICAL_HOME = (J1=0°, J2=0°, J3=90°, J4=0°)` wynika z oficjalnej semantyki
  URDF/MoveIt i służy diagnostyce mechaniki.
- `VALE_NEUTRAL` jest pożądaną pozą głowy: pozycja 3D, logiczne J4=0° przy
  sprzętowym centrum π, ekran pionowo i forward
  skierowany w `BASE -Y`. Solver wyznacza z niej kąty; neutral nie jest aliasem home.

## HeadPoseSolver

Wejście:

- cel 3D;
- bieżący stan J1–J4;
- limity URDF;
- preferowana pozycja neutralna;
- wagi gaze, pozycji, ruchu, neutral, limitów i obciążenia J4.

Wyjście zawiera logiczne/URDF/sprzętowe kąty, pozycję i orientację ekranu,
`position_error`, `target_alignment_error`, minimalny margines limitu, składniki
kosztu i krótkie uzasadnienie. Orientacja ekranu ma najwyższy priorytet; koszt ruchu
i J4 zachęca solver do angażowania całego ramienia bez flipów.

## AttentionTarget i tracking

LAB oferuje CENTER, ±15°, ±30°, góra/dół, diagonale, NEAR/FAR oraz ręczny punkt XYZ.
Widok engineering pokazuje marker celu, display-forward i target ray.

Detekcja twarzy przechodzi przez deadzone, smoothing, confidence gate i persistence.
Dopiero potem `CameraAttentionProjector` tworzy promień kamery oraz punkt w `BASE`.
Tracking nie zapisuje bezpośrednio kąta pan/tilt i nie steruje samym J4.

Głębokość twarzy jest obecnie szacowana na 0.85 m. To jawne ograniczenie do czasu
stereo/depth lub kalibracji rozmiaru twarzy.

## Ruch i kontrola laboratorium

Wszystkie cztery osie korzystają z jednej trajektorii quintic z ciągłą pozycją,
prędkością i przyspieszeniem. Najwolniejsza oś ustala czas wspólnego dojścia.
LAB udostępnia PAUSE, STEP, RESET, VALE NEUTRAL, MECHANICAL HOME oraz 0.1×, 0.25×,
0.5× i 1×.

## Weryfikacja

Testy obejmują:

- konwersje Logical/URDF/Hardware i szczególnie J4;
- komplet ramek i FK znanej pozycji;
- brak zależności mechaniki od viewer camera;
- cele lewo/prawo/góra/dół z błędem kierunku poniżej 3°;
- limity i marginesy;
- udział całego ramienia, nie tylko J4;
- rozdzielenie neutral/home;
- projekcję obserwacji CAMERA → AttentionTarget w BASE;
- stabilność i ciągłość istniejącej trajektorii.

## Co pozostaje przed prawdziwym ruchem

1. Finalny CAD adaptera i pomiar rzeczywistego transformu `J4 → DISPLAY_FACE`.
2. Pomiar masy, środka ciężkości i momentu bezwładności kompletnej głowy.
3. Walidacja EoAT/wrist mode na konkretnym firmware i mechanice użytkownika.
4. Kalibracja zer serw, znaków osi i limitów na odłączonym stanowisku testowym.
5. Collision model, cable routing, soft limits, watchdog i fizyczny E-stop.
6. Dopiero potem kontrolowane próby low-speed. Samo podłączenie USB nie aktywuje ruchu.

Naturalność społeczna, mikrogesty i charakterystyczne animacje należą do kolejnego
etapu. v0.9.2 celowo koncentruje się na zgodności celu, głowy i mechaniki.
