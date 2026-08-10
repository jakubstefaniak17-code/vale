# Audio Pipeline 0.7

`SoundDeviceAudioInputProvider` dostarcza mono 16 kHz do adaptacyjnego
`EnergyVoiceActivityDetector`. Próg dostosowuje się do szumu pokoju, a 0,9 s ciszy kończy
wypowiedź bez ucinania krótkich naturalnych pauz. `faster-whisper-small` rozpoznaje polski
lokalnie na CPU/int8 z polskim initial promptem. Piper `pl_PL-gosia-medium` generuje
22050 Hz i strumieniuje kolejne gotowe fragmenty przez sounddevice.

Tryb jest half-duplex. Po wykryciu końca wypowiedzi mikrofon zostaje wyciszony do końca
odpowiedzi TTS, co blokuje pętlę odsłuchu własnego głosu. `Esc`/Przerwij anuluje audio,
STT, LLM i TTS. Surowe audio nie jest zapisywane. Brak mikrofonu/STT/TTS nie powoduje
crasha: pozostaje wejście i wyjście tekstowe.

Test na docelowym komputerze wykrył mikrofon i głośniki Realtek. Piper został załadowany
i odtworzył dwie rzeczywiste polskie próbki; po streamingu pierwsze audio rozpoczęło się
po około 2,68 s. Odsłuchowa jakość głosu nadal zależy od lekkiego modelu Gosia.
