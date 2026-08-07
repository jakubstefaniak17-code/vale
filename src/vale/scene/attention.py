from __future__ import annotations

from dataclasses import dataclass

from vale.perception.models import AttentionTargetType, HumanAttentionTarget
from vale.scene.behavior import SceneBehaviorDecision
from vale.scene.models import SceneSnapshot
from vale.understanding.models import BehaviorIntent


class SceneAttentionAdapter:
    """Resolves a scene intent to a normalized target for the existing safety controller."""

    def select(
        self, decision: SceneBehaviorDecision, snapshot: SceneSnapshot
    ) -> HumanAttentionTarget | None:
        if decision.target_id is None or decision.intent is BehaviorIntent.IGNORE:
            return None
        for item in snapshot.objects:
            if item.object_id != decision.target_id:
                continue
            x, y = item.box.center
            error_x = (x - 0.5) * 2.0
            error_y = (y - 0.5) * 2.0
            target_type = (
                AttentionTargetType.POINTING_TARGET
                if decision.intent is BehaviorIntent.LOOK_AT_POINTED_OBJECT
                else AttentionTargetType.OBJECT
            )
            return HumanAttentionTarget(
                target_type,
                error_x,
                error_y,
                error_x * 0.45,
                error_y * 0.45,
                decision.confidence,
            )
        return None


@dataclass(frozen=True, slots=True)
class RoomScanTarget:
    zone_id: str
    normalized_x: float
    normalized_y: float = 0.0


class RoomScanSequence:
    """Attention-level left/centre/right scan; actuator limits remain downstream."""

    TARGETS = (
        RoomScanTarget("left", -0.72),
        RoomScanTarget("front", 0.0),
        RoomScanTarget("right", 0.72),
        RoomScanTarget("front", 0.0),
    )

    def __init__(self, dwell_seconds: float = 0.8) -> None:
        self.dwell_seconds = dwell_seconds
        self._started_at: float | None = None

    def start(self, timestamp: float) -> None:
        self._started_at = timestamp

    def stop(self) -> None:
        self._started_at = None

    def target(self, timestamp: float) -> RoomScanTarget | None:
        if self._started_at is None:
            return None
        index = int((timestamp - self._started_at) / self.dwell_seconds)
        if index >= len(self.TARGETS):
            self.stop()
            return None
        return self.TARGETS[max(0, index)]
