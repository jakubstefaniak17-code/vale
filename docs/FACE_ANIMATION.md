# Face Animation 0.9

`ExpressionPlan` koordynuje BodyPose, gaze, brwi, powieki, speaking energy, styl
ruchu i fazę tury. Renderer obsługuje `OPEN`, `VALE_LISTENING`, `VALE_THINKING`,
`VALE_SPEAKING`, `BARGE_IN`, `PRIVACY` i `RECOVERY`. Profil docelowego ekranu to
DFRobot DFR1262 2400 × 1080 (20:9). Action units są sygnałami ekspresji robota, nie
deklaracją biologicznych emocji.

## Warstwa odziedziczona z 0.7

Jeden `FaceIntentArbiter` wybiera stan według priorytetu:
Privacy > Error > Listening > Thinking > Speaking > Nonverbal Reaction > Idle.

`RobotFaceDisplay` interpoluje niezależnie gaze X/Y, eye openness, eye squint, lewą i
prawą brew. Blink pozostaje osobną animacją i nie jest zastępowany przez squint.
SKEPTICAL może podnieść jedną brew, SURPRISED obie i zwiększyć openness, a THINK używa
subtelnej asymetrii/spojrzenia. Po wygaśnięciu intent twarz wraca do baseline.
