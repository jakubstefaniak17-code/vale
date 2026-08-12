# VALE v0.9.1 — hardware-grounded Digital Twin

## Cel i architektura

Stage używa prawdziwej sceny WebGL/Three.js. Hierarchia jest ładowana z jawnego
`RobotDescription`, a każda transformacja dziecka wynika z transformacji rodzica:

`base_link → J1/link1 → J2/link2 → J3/link3 → J4/vale_display_mount`.

Ta sama docelowa pozycja przechodzi przez synchronizowany generator trajektorii
quintic C2, a następnie zasila Digital Twin. `RoArmActuator` przyjmuje ten sam typ
pozycji lub trajektorii i opakowuje oficjalny protokół JSON urządzenia.

## Pochodzenie i uczciwość modelu

| Element | Status | Źródło |
| --- | --- | --- |
| osie, origins, limity J1–J4 | official | Waveshare `roarm_description` URDF |
| meshe `base_link`, `link1–3` | official | pakiet `roarm_description`, MIT |
| payload 0,5 kg / zasięg Ø 1 m | official product data | Waveshare RoArm-M2-S |
| panel 162,56 × 74,46 mm, 2400 × 1080 | manufacturer | DFRobot DFR1262 |
| housing, adapter ekranu, baza i kamera | VALE prototype | oczekuje na finalny CAD |
| velocity/acceleration/jerk | conservative estimate | oczekuje na pomiary stanowiskowe |

Import pochodzi z oficjalnego repozytorium ROS2
`waveshareteam/roarm_ws_em0`, revision
`f06b2ed6c1ddc5b7690975fdbba84aab626a2229`. Plik `package.xml` deklaruje licencję
MIT dla `roarm_description`. Three.js jest dołączony na licencji MIT. Szczegóły są
też zapisane maszynowo w `robot-description.json`.

## Pipeline assetów

`tools/import_roarm_description.py` kopiuje oficjalny URDF, meshe i deklarację
licencji oraz generuje webowy manifest. Konwersja nie odbywa się przy starcie.
Renderer ładuje lokalne STL, dzięki czemu aplikacja działa bez internetu.

## Ruch

- pozycja, prędkość i przyspieszenie są funkcją delta-time;
- wspólny czas trajektorii synchronizuje zakończenie ruchu J1–J4;
- początek zachowuje bieżącą prędkość/przyspieszenie, koniec ma zerowe pochodne;
- nie ma sinusoidalnego „oddychania” przegubów;
- percepcja przechodzi przez filtr, confidence threshold, deadzone, hysteresis i hold;
- uwaga eskaluje `EYES → DISPLAY/J4 → ARM/J1`;
- fizyczne limity są zawsze zaciskane przed wykonaniem.

Nie dodano silnika physics: na tym etapie deterministyczna FK, ograniczenia trajektorii
i test prześwitu bazy dostarczają potrzebnej wartości bez ciężkiego runtime. Pełna
kolizja, dynamika masy i grawitacja wymagają finalnego CAD oraz pomiarów.

## Narzędzia LAB

LAB udostępnia PRODUCT/ENGINEERING, orbit/zoom/reset, osie i nazwy jointów,
workspace, frustum kamery, wymiary, grid biurka, Joint Inspector, metryki jitteru,
Pose Editor z limitami URDF i nagrywanie/odtwarzanie celów zachowania.

## Regresja wizualna

Referencje v0.9.1 są w `docs/assets/visual-regression/v0.9.1/`: FRONT IDLE,
SIDE IDLE, ATTEND, LISTEN, CURIOUS i SLEEP. Ukryte parametry testowe
`visualPose`/`visualView` ustawiają deterministyczny kadr bez tworzenia drugiego
modelu ruchu.

## Protokół przyszłego hardware

`RoArmActuator` używa komend producenta: `T=102` dla czterech jointów w radianach,
`T=105`/`T=1051` dla feedbacku i `T=123` dla zatrzymania. Domyślny baud to 115200.
Samo podłączenie ramienia nie włącza ruchu: potrzebne są finalny adapter, zasilanie,
kalibracja kierunków/zera, bezpieczne limity i test E-stop.

## Źródła techniczne

- https://github.com/waveshareteam/roarm_m2
- https://github.com/waveshareteam/roarm_ws_em0
- https://docs.ros.org/en/humble/Tutorials/URDF/Building-a-Movable-Robot-Model-with-URDF.html
- https://control.ros.org/jazzy/doc/ros2_controllers/joint_trajectory_controller/doc/userdoc.html
- https://control.ros.org/lyrical/doc/ros2_controllers/joint_trajectory_controller/doc/trajectory.html

