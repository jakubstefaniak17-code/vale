from __future__ import annotations

from dataclasses import dataclass

from vale.perception.models import HumanAttentionTarget
from vale.scene.behavior import SceneBehaviorDecision
from vale.scene.models import SceneSnapshot
from vale.understanding.models import HumanUnderstandingState


@dataclass(frozen=True, slots=True)
class WorldModelV3State:
    timestamp: float
    human: HumanUnderstandingState
    scene: SceneSnapshot
    behavior: SceneBehaviorDecision
    attention: HumanAttentionTarget | None
    privacy_active: bool = False


class WorldModelV3:
    """Immutable fusion point for human, scene, behavior and attention state."""

    def __init__(self) -> None:
        from vale.understanding.models import BehaviorIntent

        empty_behavior = SceneBehaviorDecision(BehaviorIntent.IGNORE, 1.0, None, "initial")
        self._state = WorldModelV3State(
            0.0, HumanUnderstandingState(), SceneSnapshot(), empty_behavior, None
        )

    @property
    def state(self) -> WorldModelV3State:
        return self._state

    def update(
        self,
        timestamp: float,
        human: HumanUnderstandingState,
        scene: SceneSnapshot,
        behavior: SceneBehaviorDecision,
        attention: HumanAttentionTarget | None,
        privacy: bool = False,
    ) -> WorldModelV3State:
        if privacy:
            scene = SceneSnapshot(timestamp=timestamp, privacy_active=True)
            attention = None
        self._state = WorldModelV3State(
            timestamp,
            human,
            scene,
            behavior,
            attention,
            privacy,
        )
        return self._state
