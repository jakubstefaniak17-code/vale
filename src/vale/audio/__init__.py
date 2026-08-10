"""Local, privacy-preserving audio providers for VALE."""

from vale.audio.providers import (
    AudioInputProvider,
    SpeechSynthesisProvider,
    SpeechToTextProvider,
)

__all__ = ["AudioInputProvider", "SpeechSynthesisProvider", "SpeechToTextProvider"]
