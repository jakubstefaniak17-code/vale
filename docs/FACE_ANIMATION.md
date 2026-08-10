# Face Animation 0.7

Jeden `FaceIntentArbiter` wybiera stan według priorytetu:
Privacy > Error > Listening > Thinking > Speaking > Nonverbal Reaction > Idle.

`RobotFaceDisplay` interpoluje niezależnie gaze X/Y, eye openness, eye squint, lewą i
prawą brew. Blink pozostaje osobną animacją i nie jest zastępowany przez squint.
SKEPTICAL może podnieść jedną brew, SURPRISED obie i zwiększyć openness, a THINK używa
subtelnej asymetrii/spojrzenia. Po wygaśnięciu intent twarz wraca do baseline.
