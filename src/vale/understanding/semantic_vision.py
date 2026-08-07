from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from threading import Condition, Lock, Thread
from time import monotonic, perf_counter
from typing import Protocol

import numpy as np

from vale.understanding.models import Evidence, EvidenceSource, KnowledgeLevel, SemanticInference


@dataclass(frozen=True, slots=True)
class SemanticVisionRequest:
    timestamp: float
    trigger: str
    frames: tuple[np.ndarray, ...]


class SemanticVisionProvider(Protocol):
    name: str
    available: bool

    def analyze(self, request: SemanticVisionRequest) -> Mapping[str, object]: ...

    def close(self) -> None: ...


class DisabledSemanticVisionProvider:
    name = "disabled"
    available = False

    def analyze(self, request: SemanticVisionRequest) -> Mapping[str, object]:
        del request
        return {}

    def close(self) -> None:
        return None


class LocalCallableSemanticVisionProvider:
    """Adapter for a future local VLM callable; never implies cloud access."""

    name = "local-callable-vlm"
    available = True

    def __init__(self, inference: Callable[[SemanticVisionRequest], Mapping[str, object]]) -> None:
        self._inference = inference

    def analyze(self, request: SemanticVisionRequest) -> Mapping[str, object]:
        return self._inference(request)

    def close(self) -> None:
        return None


class TemporaryFrameBuffer:
    """Small RAM-only ring; never writes camera frames to disk."""

    def __init__(self, maximum_frames: int = 8) -> None:
        self._frames: deque[np.ndarray] = deque(maxlen=max(1, maximum_frames))

    def append(self, frame: np.ndarray) -> None:
        self._frames.append(frame.copy())

    def snapshot(self) -> tuple[np.ndarray, ...]:
        return tuple(frame.copy() for frame in self._frames)

    def clear(self) -> None:
        self._frames.clear()

    def __len__(self) -> int:
        return len(self._frames)


def validate_semantic_response(payload: Mapping[str, object]) -> SemanticInference | None:
    action = payload.get("action")
    confidence = payload.get("confidence")
    evidence_raw = payload.get("evidence")
    uncertainty = payload.get("uncertainty", "high")
    object_name = payload.get("object")
    if not isinstance(action, str) or not action.strip():
        return None
    if not isinstance(confidence, (int, float)) or isinstance(confidence, bool):
        return None
    confidence_value = float(confidence)
    if not 0.0 <= confidence_value <= 1.0:
        return None
    if not isinstance(evidence_raw, list) or not all(
        isinstance(item, str) for item in evidence_raw
    ):
        return None
    if not isinstance(uncertainty, str):
        return None
    if object_name is not None and not isinstance(object_name, str):
        return None
    evidence = tuple(
        Evidence(item, EvidenceSource.SEMANTIC_VISION, confidence_value, KnowledgeLevel.INFERENCE)
        for item in evidence_raw
    )
    return SemanticInference(
        action.strip().upper(),
        confidence_value,
        evidence,
        {action.strip().upper(): confidence_value},
        object_name,
        uncertainty,
    )


class SemanticVisionWorker:
    """Event-driven, bounded VLM worker isolated from motion and GUI loops."""

    def __init__(self, provider: SemanticVisionProvider, cooldown_seconds: float = 5.0) -> None:
        self.provider = provider
        self.cooldown_seconds = max(1.0, cooldown_seconds)
        self.buffer = TemporaryFrameBuffer()
        self._condition = Condition()
        self._lock = Lock()
        self._pending: SemanticVisionRequest | None = None
        self._latest = SemanticInference()
        self._enabled = False
        self._running = False
        self._thread: Thread | None = None
        self._last_submit = float("-inf")
        self.last_latency_ms = 0.0
        self.dropped_requests = 0
        self.last_error: str | None = None

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = Thread(target=self._run, name="vale-semantic-vision", daemon=True)
        self._thread.start()

    def add_frame(self, frame: np.ndarray) -> None:
        if self._enabled:
            self.buffer.append(frame)

    def trigger(self, trigger: str, now: float) -> bool:
        if (
            not self._enabled
            or not self.provider.available
            or now - self._last_submit < self.cooldown_seconds
        ):
            return False
        request = SemanticVisionRequest(now, trigger, self.buffer.snapshot())
        if not request.frames:
            return False
        with self._condition:
            if self._pending is not None:
                self.dropped_requests += 1
            self._pending = request
            self._last_submit = now
            self._condition.notify()
        return True

    def result(self) -> SemanticInference:
        with self._lock:
            return self._latest

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled and self.provider.available
        if not self._enabled:
            self.clear()

    def clear(self) -> None:
        with self._condition:
            self._pending = None
        self.buffer.clear()
        with self._lock:
            self._latest = SemanticInference()
        self.last_error = None

    def close(self) -> None:
        self._running = False
        with self._condition:
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.clear()
        self.provider.close()

    def _run(self) -> None:
        while self._running:
            with self._condition:
                if self._pending is None and self._running:
                    self._condition.wait(timeout=0.25)
                request, self._pending = self._pending, None
            if request is None or not self._enabled:
                continue
            started = perf_counter()
            try:
                result = validate_semantic_response(self.provider.analyze(request))
                if result is None:
                    self.last_error = "malformed semantic vision response"
                    continue
                with self._lock:
                    self._latest = result
                self.last_error = None
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {exc}"
            finally:
                self.last_latency_ms = (perf_counter() - started) * 1000.0
                request = SemanticVisionRequest(monotonic(), "cleared", ())
