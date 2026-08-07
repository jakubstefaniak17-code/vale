# Human World Model

`HumanWorldModel` jest lokalnym, kompaktowym kontekstem bieżącej sesji. Nie jest
profilem psychologicznym ani systemem identyfikacji osoby.

Przechowuje aktualny `HumanUnderstandingState`, bieżący epizod oraz trzy widoki:

- immediate: domyślnie 8 sekund;
- recent: domyślnie 5 minut;
- session: maksymalnie 512 zdarzeń.

Stan opisuje obecność, postawę, lokomocję, akcję, inference, poziom ruchu, novelty,
social salience, uwagę, epizod i ostatnie znaczące zdarzenie. Historia pozostaje w
zdarzeniach/epizodach, nie jest kopiowana bez końca do bieżącego stanu.

Wyjątek World Model jest granicą fail-safe: BehaviorIntent zostaje zmieniony na
`IGNORE`. World Model nie ma dostępu do MotionPlanner. Privacy zeruje bieżący stan,
zdarzenia i epizod.
