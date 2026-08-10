from __future__ import annotations

from dataclasses import dataclass

from vale.motion.models import MotionState
from vale.perception.models import HumanAttentionTarget
from vale.scene.behavior import SceneBehaviorDecision
from vale.scene.models import SceneSnapshot
from vale.scene.social_presence import UnifiedAttentionTarget
from vale.understanding.models import HumanUnderstandingState, SemanticHumanEvent


@dataclass(frozen=True, slots=True)
class WorldModelV3State:
    timestamp: float
    human: HumanUnderstandingState
    scene: SceneSnapshot
    behavior: SceneBehaviorDecision
    attention: HumanAttentionTarget | None
    privacy_active: bool = False
    unified_attention: UnifiedAttentionTarget | None = None
    system_state: str = "STARTING"
    motion: MotionState | None = None
    actuator_mode: str = "simulation"
    motion_enabled: bool = False
    estop_latched: bool = False
    recent_events: tuple[SemanticHumanEvent, ...] = ()
    social_presence_reason: str = "initial"


UnifiedWorldState = WorldModelV3State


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

    def update_unified(
        self,
        timestamp: float,
        human: HumanUnderstandingState,
        scene: SceneSnapshot,
        behavior: SceneBehaviorDecision,
        attention: HumanAttentionTarget | None,
        unified_attention: UnifiedAttentionTarget | None,
        system_state: str,
        motion: MotionState,
        actuator_health: dict[str, object],
        recent_events: tuple[SemanticHumanEvent, ...] = (),
        privacy: bool = False,
    ) -> UnifiedWorldState:
        if privacy:
            scene = SceneSnapshot(timestamp=timestamp, privacy_active=True)
            attention = None
            unified_attention = None
        self._state = WorldModelV3State(
            timestamp=timestamp,
            human=human,
            scene=scene,
            behavior=behavior,
            attention=attention,
            privacy_active=privacy,
            unified_attention=unified_attention,
            system_state=system_state,
            motion=motion,
            actuator_mode=str(actuator_health.get("mode", "unknown")),
            motion_enabled=bool(actuator_health.get("motion_enabled", False)),
            estop_latched=bool(actuator_health.get("estop_latched", False)),
            recent_events=recent_events[-16:],
            social_presence_reason=(
                behavior.reason if unified_attention is None else unified_attention.reason
            ),
        )
        return self._state


UnifiedWorldModel = WorldModelV3
