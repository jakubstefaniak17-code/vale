# Model ruchu VALE V0

Obraz używa `[-1, 1]`: `(0, 0)` to środek, dodatnie X jest po prawej, dodatnie Y
na dole. PAN/TILT są stopniami w konfigurowalnych zakresach; nie zakładamy 0–180°.

HeadTrackingController aktualizuje desired pose tylko za zgodą Attention.
MotionPlanner prowadzi actual pose do celu z ograniczeniem prędkości, przyspieszenia,
drogi hamowania i software limits.

Spokojny ruch tworzą: low-pass, deadzone, osobne progi histerezy, stability delay,
minimum meaningful movement, lost-target hold oraz opóźniony neutral return. RAW
wyłącza behawioralną zwłokę i deadzone. VALE preferuje jeden czytelny ruch.

EyeHeadCoordinator reaguje szybciej niż głowa. Przy małym błędzie porusza źrenice;
większy lub trwały błąd angażuje głowę. Podczas ruchu oczy zmniejszają wychylenie.
Funkcję wyłącza `attention.eye_head_coordination`.

Emergency stop zeruje ruch i blokuje planner do jawnego wznowienia. Motion Lab jest
jedynym właścicielem MotionCommand; Vision nigdy nie steruje serwami bezpośrednio.
