from __future__ import annotations

import time
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from vale.scene.local_ai import (
    GroundingDINOProvider,
    ObjectQuery,
    RamFrameBuffer,
    SmolVLM2Provider,
    VisualContextResult,
)
from vale.scene.models import ObjectDetection
from vale.scene.scheduler import (
    GPUResourceArbiter,
    InferenceJob,
    LatestInferenceQueue,
    TaskKind,
)


class LocalAIDebugMode(StrEnum):
    CORE_ONLY = "CORE ONLY"
    DEPTH_AI = "DEPTH AI"
    SEMANTIC_OBJECT_AI = "SEMANTIC OBJECT AI"
    VLM = "VLM"
    FULL_LOCAL_AI = "FULL LOCAL AI"
    SOCIAL_PRESENCE_DEBUG = "SOCIAL PRESENCE DEBUG"


@dataclass(frozen=True, slots=True)
class LocalAIStatus:
    mode: LocalAIDebugMode = LocalAIDebugMode.CORE_ONLY
    active_model: str = "none"
    gpu_name: str = "unavailable"
    vram_used_mb: int = 0
    vram_total_mb: int = 0
    queue_length: int = 0
    last_inference: str = "none"
    last_latency_ms: float = 0.0
    last_error: str | None = None
    depth_status: str = "FALLBACK"
    grounding_status: str = "OFF"
    vlm_status: str = "OFF"
    vram_budget_mb: int = 0


def gpu_status() -> tuple[str, int, int]:
    try:
        import torch

        if not torch.cuda.is_available():
            return "CPU", 0, 0
        free, total = torch.cuda.mem_get_info()
        return (
            torch.cuda.get_device_name(0),
            round((total - free) / 1024 / 1024),
            round(total / 1024 / 1024),
        )
    except (ImportError, RuntimeError):
        return "unavailable", 0, 0


class LocalAIController:
    """Event-driven semantic/VLM controller; no inference is executed on the UI thread."""

    def __init__(
        self,
        grounding: GroundingDINOProvider | None = None,
        vlm: SmolVLM2Provider | None = None,
        mode: LocalAIDebugMode = LocalAIDebugMode.CORE_ONLY,
        gpu_arbiter: GPUResourceArbiter | None = None,
    ) -> None:
        self.grounding = grounding
        self.vlm = vlm
        self.mode = mode
        self.gpu_arbiter = gpu_arbiter
        self.frames = RamFrameBuffer()
        self.queue = LatestInferenceQueue(stale_after_seconds=8.0)
        self.queue.start()

    def submit_frame(self, frame: np.ndarray, timestamp: float) -> None:
        self.frames.append(frame, timestamp)

    def trigger_object_query(
        self, frame: np.ndarray, timestamp: float, labels: tuple[str, ...]
    ) -> None:
        if self.grounding is None:
            return
        if self.gpu_arbiter is not None:
            decision = self.gpu_arbiter.decide(TaskKind.VISION_SEMANTIC, 800, 0)
            if not decision.allowed:
                return
        provider = self.grounding
        query = ObjectQuery(labels)
        self.queue.submit(
            InferenceJob(
                "grounding",
                TaskKind.VISION_SEMANTIC,
                timestamp,
                5.0,
                lambda: provider.query(frame, query, timestamp),
            )
        )

    def trigger_vlm(self, timestamp: float, question: str) -> None:
        if self.vlm is None:
            return
        if self.gpu_arbiter is not None:
            decision = self.gpu_arbiter.decide(TaskKind.VISION_VLM, 900, 0)
            if not decision.allowed:
                return
        provider = self.vlm
        frames = self.frames.sampled()
        self.queue.submit(
            InferenceJob(
                "vlm",
                TaskKind.VISION_VLM,
                timestamp,
                8.0,
                lambda: provider.ask(frames, question, timestamp),
            )
        )

    def grounding_result(self) -> tuple[ObjectDetection, ...]:
        outcome = self.queue.outcome("grounding")
        if outcome is None or outcome.error or outcome.stale:
            return ()
        return tuple(outcome.value)

    def vlm_result(self, now: float | None = None) -> VisualContextResult | None:
        outcome = self.queue.outcome("vlm")
        if outcome is None:
            return None
        timestamp = time.monotonic() if now is None else now
        if outcome.error or outcome.stale or timestamp - outcome.timestamp > 8.0:
            return VisualContextResult.unknown(outcome.timestamp, outcome.error or "stale result")
        return outcome.value if isinstance(outcome.value, VisualContextResult) else None

    def status(self) -> LocalAIStatus:
        name, used, total = gpu_status()
        candidates = [self.queue.outcome("grounding"), self.queue.outcome("vlm")]
        latest = max(
            (item for item in candidates if item is not None),
            key=lambda item: item.completed_at,
            default=None,
        )
        return LocalAIStatus(
            self.mode,
            "none" if latest is None else latest.key,
            name,
            used,
            total,
            self.queue.queue_length,
            "none" if latest is None else latest.key,
            0.0 if latest is None else max(0.0, (latest.completed_at - latest.timestamp) * 1000.0),
            None if latest is None else latest.error,
            "FALLBACK",
            "READY" if self.grounding is not None else "OFF",
            "READY" if self.vlm is not None else "OFF",
            0,
        )

    def clear(self) -> None:
        self.frames.clear()
        self.queue.clear()

    def close(self) -> None:
        self.clear()
        self.queue.close()
        if self.grounding is not None:
            self.grounding.close()
        if self.vlm is not None:
            self.vlm.close()
