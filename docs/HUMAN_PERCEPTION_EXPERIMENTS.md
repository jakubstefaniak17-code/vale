# Human Perception Lab V1 — eksperymenty na żywo

W każdym scenariuszu zanotuj: stan percepcji, zachowanie uwagi, zachowanie głowy,
false positives, opóźnienie widoczne w GUI i subiektywną naturalność 1–5. Nie zapisuj
obrazu, jeśli uczestnik nie wyraził osobnej zgody; screenshoty wykonuj świadomie.

| ID | Scenariusz | Oczekiwana percepcja | Uwaga i głowa |
|---|---|---|---|
| A | Użytkownik siedzi nieruchomo | `SITTING`, brak powtarzanych eventów | twarz, spokojna głowa |
| B | Użytkownik wstaje | `STAND_UP` → `STANDING`, `STOOD_UP` raz | płynny TILT za głową |
| C | Użytkownik siada | `SIT_DOWN` → `SITTING`, `SAT_DOWN` raz | płynny TILT, bez oscylacji |
| D | Marsz lewo → prawo | `MOVING`/`WALKING` | prowadzenie za człowiekiem |
| E | Marsz prawo → lewo | `MOVING`/`WALKING` | bez szybkich zmian targetu |
| F | Podejście do kamery | `APPROACHING` | względna skala, bez fałszywych metrów |
| G | Oddalenie od kamery | `MOVING_AWAY` | stabilny target |
| H | Machanie lewą ręką | `WAVE_LEFT`, event raz | oczy najpierw, mały ruch głowy |
| I | Machanie prawą ręką | `WAVE_RIGHT`, event raz | oczy najpierw, powrót do twarzy |
| J | Obie ręce w górę | `BOTH_HANDS_RAISED` | krótki gaze na dłonie |
| K | Wskazanie lewo/prawo | `POINTING_LEFT/RIGHT` lub `UNKNOWN` | bez zgadywania i bez szarpnięcia |
| L | Obrót ciała | profil/partial pose, możliwe `LEANING` | utrzymanie obecnego person_id |
| M | Wyjście z kadru | `PERSON_LEFT` raz | HOLD → LOST → neutral |
| N | Powrót do kadru | `PERSON_ENTERED` raz | ponowne łagodne przejęcie celu |
| O | Twarz zasłonięta, torso widoczne | body visible, nie natychmiast LOST | target upper torso |
| P | Częściowa okluzja | niższy confidence, brak skoku | wolniejsza/żadna gwałtowna reakcja |
| Q | Słabe światło | możliwy fallback body/face | aplikacja pozostaje responsywna |
| R | Szybki niespodziewany ruch | `SUDDEN_MOVEMENT`, wysoki salience | limity MotionPlanner zachowane |

## Formularz wyniku

Skopiuj dla każdego scenariusza:

```text
ID:
Perception state / gesture:
Attention target:
Head behavior:
False positives:
Pose FPS / pipeline latency / drops:
Naturalność 1–5:
Uwagi:
```

Kryterium zaliczenia: brak awarii, brak bezpośredniego/nieograniczonego ruchu, Privacy
czyści overlay, Emergency Stop zatrzymuje ruch, a zdarzenia semantyczne nie są
emitowane w każdej klatce.
