# Behavior Engine V0

Behavior Engine podejmuje selektywną decyzję niewerbalną. Wejściem są state,
zdarzenia, novelty, social salience, emergency i historia reakcji. Wyjściem jest
`BehaviorIntent`, nigdy polecenie serwa.

Przykłady:

- typing/desk movement/small motion → `IGNORE`;
- stood up/walking → `FOLLOW_PERSON`;
- wave → `ACKNOWLEDGE_WAVE`;
- pointing → `LOOK_AT_GESTURE`;
- left frame → `WATCH_LEAVING_PERSON`;
- returned → `REACQUIRE_PERSON`;
- novel UNKNOWN → `CURIOUS_LOOK` tylko po przekroczeniu progu.

Cooldown usuwa szybkie duplikaty. Habituacja zmniejsza reakcję na powtarzalne
zdarzenia, ale wave zachowuje wysoką istotność społeczną. Historia jest ograniczona
do 64 decyzji. Emergency zawsze daje `IGNORE`, ponieważ faktyczne zatrzymanie jest
realizowane przez nadrzędną warstwę bezpieczeństwa.
