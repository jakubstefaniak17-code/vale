from __future__ import annotations

from collections import deque
from time import perf_counter

from vale.perception.models import HumanObservation, HumanState
from vale.understanding.action_provider import ActionRecognitionProvider
from vale.understanding.models import (
    ActionType,
    Evidence,
    EvidenceSource,
    KnowledgeLevel,
    RecognizedAction,
)
from vale.understanding.temporal_features import TemporalFeatureExtractor, TemporalFeatures


class TemporalActionRecognizer:
    """Bounded 1–5 second action recognition facade with exception fallback."""

    def __init__(
        self,
        provider: ActionRecognitionProvider,
        window_seconds: float = 3.0,
        maximum_samples: int = 75,
    ) -> None:
        self.provider = provider
        self.window_seconds = max(1.0, min(5.0, window_seconds))
        self._samples: deque[HumanObservation] = deque(maxlen=max(2, maximum_samples))
        self.extractor = TemporalFeatureExtractor()
        self.last_features = TemporalFeatures(
            0.0,
            0.0,
            0,
            0.0,
            (),
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            180.0,
            180.0,
            180.0,
            180.0,
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            0.0,
            0.0,
            0,
            0,
        )
        self.last_latency_ms = 0.0
        self.last_error: str | None = None

    def update(
        self, observation: HumanObservation | None, fast_state: HumanState, now: float
    ) -> RecognizedAction:
        if observation is None:
            self._prune(now)
            return RecognizedAction(ActionType.UNKNOWN, 0.0, now)
        self._samples.append(observation)
        self._prune(now)
        started = perf_counter()
        self.last_features = self.extractor.extract(tuple(self._samples))
        try:
            result = self.provider.recognize(self.last_features, fast_state)
            self.last_error = None
        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            result = RecognizedAction(
                ActionType.UNKNOWN,
                0.0,
                now,
                (
                    Evidence(
                        "action provider failed safely",
                        EvidenceSource.DERIVED,
                        1.0,
                        KnowledgeLevel.OBSERVATION,
                    ),
                ),
                "fallback",
            )
        self.last_latency_ms = (perf_counter() - started) * 1000.0
        return result

    def clear(self) -> None:
        self._samples.clear()
        self.last_error = None

    def close(self) -> None:
        self.clear()
        self.provider.close()

    def _prune(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._samples and self._samples[0].timestamp < cutoff:
            self._samples.popleft()
