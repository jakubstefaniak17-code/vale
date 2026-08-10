# Nonverbal Behavior 0.7

Model zwraca semantykę, nie parametry animacji. Planner mapuje ACKNOWLEDGE, AGREE,
DISAGREE, THINK, SKEPTICAL, UNCERTAIN, CURIOUS, AMUSED i SURPRISED na ograniczony
`FaceIntent` i mały gest 2DOF. Uwzględnia strength, cooldown, historię/habituację,
reaction budget, stan robota i świadomy `NO_REACTION`.

Oczy i brwi są stosowane natychmiast, a gest głowy dopiero po krótkim opóźnieniu.
Wskazanie, E-stop, Privacy lub utrata attention może przerwać gest. Nie ma udawanego
roll; THINK używa wyłącznie pan/tilt, spojrzenia i asymetrii brwi.
