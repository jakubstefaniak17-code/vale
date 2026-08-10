from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from threading import Condition, Thread
from typing import Any


class TaskKind(StrEnum):
    VISION_REALTIME = "VISION_REALTIME"
    VISION_DEPTH = "VISION_DEPTH"
    VISION_SEMANTIC = "VISION_SEMANTIC"
    VISION_VLM = "VISION_VLM"
    FUTURE_LANGUAGE_LLM = "FUTURE_LANGUAGE_LLM"
    FUTURE_STT = "FUTURE_STT"
    LANGUAGE_LLM = "LANGUAGE_LLM"
    SPEECH_TO_TEXT = "SPEECH_TO_TEXT"
    TEXT_TO_SPEECH = "TEXT_TO_SPEECH"


@dataclass(frozen=True, slots=True)
class ModelSpec:
    name: str
    estimated_vram_mb: int
    estimated_ram_mb: int
    priority: int
    event_driven: bool = False
    pinned: bool = False
    task_kind: TaskKind = TaskKind.VISION_SEMANTIC


@dataclass(frozen=True, slots=True)
class ModelStatus:
    name: str
    loaded: bool
    reason: str
    estimated_vram_mb: int
    actual_vram_mb: int = 0
    estimated_ram_mb: int = 0
    actual_ram_mb: int = 0
    priority: int = 0
    pinned: bool = False
    last_used: float = 0.0


class LocalModelManager:
    """Owns lazy model lifecycle, measured memory and priority-based eviction."""

    def __init__(
        self,
        vram_budget_mb: int = 3200,
        ram_budget_mb: int = 6000,
        memory_probe: Callable[[], tuple[int, int]] | None = None,
    ) -> None:
        self.vram_budget_mb = vram_budget_mb
        self.ram_budget_mb = ram_budget_mb
        self._specs: dict[str, ModelSpec] = {}
        self._loaders: dict[str, Callable[[], bool]] = {}
        self._unloaders: dict[str, Callable[[], None]] = {}
        self._loaded: set[str] = set()
        self._last_used: dict[str, float] = {}
        self._actual: dict[str, tuple[int, int]] = {}
        self._memory_probe = memory_probe or self._default_memory_probe

    @staticmethod
    def _default_memory_probe() -> tuple[int, int]:
        ram_mb = 0
        vram_mb = 0
        try:
            import psutil

            ram_mb = round(psutil.Process().memory_info().rss / 1024 / 1024)
        except ImportError:
            pass
        try:
            import torch

            if torch.cuda.is_available():
                vram_mb = round(torch.cuda.memory_allocated() / 1024 / 1024)
        except ImportError:
            pass
        return vram_mb, ram_mb

    def register(
        self,
        spec: ModelSpec,
        loader: Callable[[], bool],
        unloader: Callable[[], None],
    ) -> None:
        if spec.name in self._specs:
            raise ValueError(f"model already registered: {spec.name}")
        self._specs[spec.name] = spec
        self._loaders[spec.name] = loader
        self._unloaders[spec.name] = unloader

    def _estimated_usage(self) -> tuple[int, int]:
        return (
            sum(self._specs[item].estimated_vram_mb for item in self._loaded),
            sum(self._specs[item].estimated_ram_mb for item in self._loaded),
        )

    def _fits(self, spec: ModelSpec) -> bool:
        vram, ram = self._estimated_usage()
        return (
            vram + spec.estimated_vram_mb <= self.vram_budget_mb
            and ram + spec.estimated_ram_mb <= self.ram_budget_mb
        )

    def _eviction_candidates(self, incoming: ModelSpec) -> list[str]:
        return sorted(
            (
                name
                for name in self._loaded
                if not self._specs[name].pinned and self._specs[name].priority <= incoming.priority
            ),
            key=lambda name: (self._specs[name].priority, self._last_used.get(name, 0.0)),
        )

    def load(self, name: str, now: float | None = None) -> ModelStatus:
        if name not in self._specs:
            raise KeyError(name)
        timestamp = time.monotonic() if now is None else now
        spec = self._specs[name]
        if name in self._loaded:
            self._last_used[name] = timestamp
            return self.status(name, "already loaded")
        for candidate in self._eviction_candidates(spec):
            if self._fits(spec):
                break
            self.unload(candidate)
        if not self._fits(spec):
            vram, ram = self._estimated_usage()
            reason = (
                "VRAM budget exceeded"
                if vram + spec.estimated_vram_mb > self.vram_budget_mb
                else "RAM budget exceeded"
            )
            return ModelStatus(
                name,
                False,
                reason,
                spec.estimated_vram_mb,
                estimated_ram_mb=spec.estimated_ram_mb,
                priority=spec.priority,
                pinned=spec.pinned,
            )
        before_vram, before_ram = self._memory_probe()
        loaded = self._loaders[name]()
        after_vram, after_ram = self._memory_probe()
        if loaded:
            self._loaded.add(name)
            self._last_used[name] = timestamp
            self._actual[name] = (
                max(0, after_vram - before_vram),
                max(0, after_ram - before_ram),
            )
        return self.status(name, "loaded" if loaded else "provider unavailable")

    def touch(self, name: str, now: float | None = None) -> None:
        if name in self._loaded:
            self._last_used[name] = time.monotonic() if now is None else now

    def status(self, name: str, reason: str = "status") -> ModelStatus:
        spec = self._specs[name]
        actual_vram, actual_ram = self._actual.get(name, (0, 0))
        return ModelStatus(
            name,
            name in self._loaded,
            reason,
            spec.estimated_vram_mb,
            actual_vram,
            spec.estimated_ram_mb,
            actual_ram,
            spec.priority,
            spec.pinned,
            self._last_used.get(name, 0.0),
        )

    def statuses(self) -> tuple[ModelStatus, ...]:
        return tuple(self.status(name) for name in sorted(self._specs))

    def unload(self, name: str) -> None:
        if name not in self._loaded:
            return
        self._unloaders[name]()
        self._loaded.remove(name)
        self._actual.pop(name, None)

    def unload_event_models(self) -> None:
        for name in tuple(self._loaded):
            if self._specs[name].event_driven and not self._specs[name].pinned:
                self.unload(name)

    def unload_all(self) -> None:
        for name in tuple(self._loaded):
            self.unload(name)

    def loaded(self) -> tuple[str, ...]:
        return tuple(sorted(self._loaded))


@dataclass(frozen=True, slots=True)
class ArbiterDecision:
    allowed: bool
    reason: str
    usable_vram_mb: int


class GPUResourceArbiter:
    """Central policy boundary shared with future language and audio stages."""

    def __init__(self, total_vram_mb: int, normal_reserve_mb: int = 900) -> None:
        self.total_vram_mb = total_vram_mb
        self.normal_reserve_mb = normal_reserve_mb
        self.conversation_active = False
        self.future_llm_reserve_mb = 0

    def set_conversation_priority(self, active: bool, llm_reserve_mb: int = 2600) -> None:
        self.conversation_active = active
        self.future_llm_reserve_mb = llm_reserve_mb if active else 0

    @property
    def usable_vram_mb(self) -> int:
        return max(0, self.total_vram_mb - self.normal_reserve_mb - self.future_llm_reserve_mb)

    def decide(
        self, kind: TaskKind, estimated_vram_mb: int, in_use_vram_mb: int
    ) -> ArbiterDecision:
        if self.conversation_active and kind in {
            TaskKind.VISION_SEMANTIC,
            TaskKind.VISION_VLM,
        }:
            return ArbiterDecision(False, "conversation priority reserves GPU", self.usable_vram_mb)
        if in_use_vram_mb + estimated_vram_mb > self.usable_vram_mb:
            return ArbiterDecision(False, "insufficient reserved VRAM", self.usable_vram_mb)
        return ArbiterDecision(True, "allowed", self.usable_vram_mb)

    def recommended_depth_hz(self, configured_hz: float) -> float:
        return min(configured_hz, 0.5) if self.conversation_active else configured_hz


class InferenceScheduler:
    def __init__(self) -> None:
        self._last_run: dict[str, float] = {}

    def due(self, name: str, timestamp: float, frequency_hz: float, event: bool = False) -> bool:
        if frequency_hz <= 0.0 and not event:
            return False
        interval = 0.0 if event else 1.0 / frequency_hz
        last = self._last_run.get(name, float("-inf"))
        if timestamp - last < interval:
            return False
        self._last_run[name] = timestamp
        return True

    def clear(self) -> None:
        self._last_run.clear()


@dataclass(frozen=True, slots=True)
class InferenceJob:
    key: str
    kind: TaskKind
    timestamp: float
    timeout_seconds: float
    run: Callable[[], Any]


@dataclass(frozen=True, slots=True)
class InferenceOutcome:
    key: str
    timestamp: float
    completed_at: float
    value: Any = None
    error: str | None = None
    stale: bool = False


class LatestInferenceQueue:
    """Single worker: a newer job replaces an older pending job with the same key."""

    def __init__(self, stale_after_seconds: float = 8.0) -> None:
        self.stale_after_seconds = stale_after_seconds
        self._condition = Condition()
        self._pending: deque[InferenceJob] = deque()
        self._outcomes: dict[str, InferenceOutcome] = {}
        self._stop = False
        self._thread: Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = Thread(target=self._work, name="vale-local-ai", daemon=True)
        self._thread.start()

    def submit(self, job: InferenceJob) -> None:
        with self._condition:
            self._pending = deque(item for item in self._pending if item.key != job.key)
            self._pending.append(job)
            self._condition.notify()

    def outcome(self, key: str) -> InferenceOutcome | None:
        with self._condition:
            return self._outcomes.get(key)

    @property
    def queue_length(self) -> int:
        with self._condition:
            return len(self._pending)

    def clear(self) -> None:
        with self._condition:
            self._pending.clear()
            self._outcomes.clear()

    def close(self) -> None:
        with self._condition:
            self._stop = True
            self._pending.clear()
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _work(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(lambda: self._stop or self._pending)
                if self._stop:
                    return
                job = self._pending.popleft()
            started_ns = time.perf_counter_ns()
            value: Any = None
            error: str | None = None
            try:
                value = job.run()
            except Exception as caught:  # model boundary must remain fail-soft
                error = f"{type(caught).__name__}: {caught}"
            completed = time.monotonic()
            elapsed_seconds = (time.perf_counter_ns() - started_ns) / 1_000_000_000.0
            timed_out = elapsed_seconds > job.timeout_seconds
            stale = completed - job.timestamp > self.stale_after_seconds
            if timed_out:
                error = f"inference timeout after {elapsed_seconds:.2f}s"
                value = None
            outcome = InferenceOutcome(job.key, job.timestamp, completed, value, error, stale)
            with self._condition:
                latest_pending = any(
                    item.key == job.key and item.timestamp > job.timestamp for item in self._pending
                )
                if not latest_pending:
                    self._outcomes[job.key] = outcome
