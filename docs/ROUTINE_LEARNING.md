# Routine Learning V0

`RoutineMiner` analizuje zamknięte epizody i zredukowane sekwencje typów zdarzeń.
Po co najmniej trzech zgodnych wystąpieniach tworzy neutralnie nazwany kandydat,
np. `pattern-002`, z occurrences, support, typowym czasem trwania i confidence.

System nie nazywa wzorca „przerwą na kawę”. Taka nazwa byłaby inference i wymaga
dodatkowego dowodu albo przyszłego semantic reasoning.

Pamięć robocza jest ograniczona do 128 epizodów. Opcjonalny `RoutineStore` zapisuje
do SQLite wyłącznie sygnaturę zdarzeń i statystyki. Nie ma tabel obrazu, wideo,
audio, landmarków twarzy ani identyfikacji użytkownika. Nie ma online deep learningu.

`PersonalActionDataset` jest osobnym fundamentem pod przyszłe uczenie oznaczonych
gestów. Domyślnie jest wyłączony; po jawnej aktywacji zapisuje tylko sekwencję cech
szkieletu i ręczną etykietę.
