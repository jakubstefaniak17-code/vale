from __future__ import annotations

from typing import Protocol

import numpy as np

from vale.audio.models import Transcript
from vale.conversation.providers import LanguageModelProvider


class LLMProvider(LanguageModelProvider, Protocol):
    """Stable provider boundary used by cognition."""


class STTProvider(Protocol):
    def transcribe(self, samples: np.ndarray, sample_rate: int) -> Transcript: ...


class TTSProvider(Protocol):
    def speak(self, text: str) -> object: ...


class EmbeddingProvider(Protocol):
    def embed(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]: ...


class VisionProvider(Protocol):
    def describe(self, jpeg: bytes, prompt: str) -> str: ...
