# Memory 0.7

`ConversationMemoryStore` używa tego samego pliku SQLite co scena, ale osobnej tabeli
rekordów strukturalnych. Zapisuje treść, typ, źródło, confidence, confirmed, timestamps,
retencję, sensitivity i powiązane ID — nigdy obraz ani audio. Dialog pozostaje w RAM.

`USER_EXPLICIT` jest potwierdzony. `LLM_INFERENCE` zawsze staje się `UNCONFIRMED` z
retencją sesyjną. Obserwacja sceny może być trwała tylko przy odpowiedniej pewności.
Polecenia: zapamiętaj, pokaż pamięć, zapomnij, zapomnij dzisiaj, memory off oraz
session-only. Privacy blokuje retrieval i write oraz czyści working dialogue.
