from __future__ import annotations

from dataclasses import dataclass

from vale.scene.models import (
    ExpressionCue,
    InteractionType,
    SceneChangeType,
    SceneSnapshot,
    TrackState,
)
from vale.understanding.models import BehaviorIntent


@dataclass(frozen=True, slots=True)
class SceneBehaviorDecision:
    intent: BehaviorIntent
    confidence: float
    target_id: str | None
    reason: str
    maximum_duration_seconds: float = 0.8
    subtle: bool = True


class SceneBehaviorPolicy:
    """Produces attention intents only; it has no access to MotionCommand."""

    def __init__(self, cooldown_seconds: float = 1.5) -> None:
        self.cooldown_seconds = cooldown_seconds
        self._last_reaction_at = float("-inf")

    def clear(self) -> None:
        self._last_reaction_at = float("-inf")

    def decide(
        self,
        snapshot: SceneSnapshot,
        now: float,
        emergency: bool = False,
        privacy: bool = False,
    ) -> SceneBehaviorDecision:
        if emergency or privacy:
            return SceneBehaviorDecision(BehaviorIntent.IGNORE, 1.0, None, "safety gate")
        if now - self._last_reaction_at < self.cooldown_seconds:
            return SceneBehaviorDecision(BehaviorIntent.IGNORE, 1.0, None, "cooldown")
        decision = self._candidate(snapshot)
        if decision.intent is not BehaviorIntent.IGNORE:
            self._last_reaction_at = now
        return decision

    @staticmethod
    def _candidate(snapshot: SceneSnapshot) -> SceneBehaviorDecision:
        for ray in snapshot.pointing:
            if ray.target_object_id is not None and ray.confidence >= 0.5:
                return SceneBehaviorDecision(
                    BehaviorIntent.LOOK_AT_POINTED_OBJECT,
                    ray.confidence,
                    ray.target_object_id,
                    "confirmed pointing target",
                    1.2,
                )
        for interaction in snapshot.interactions:
            if interaction.type is InteractionType.HOLDING:
                return SceneBehaviorDecision(
                    BehaviorIntent.TRACK_HELD_OBJECT_SHORT,
                    interaction.confidence,
                    interaction.object_id,
                    "temporally confirmed held object",
                    1.0,
                )
            return SceneBehaviorDecision(
                BehaviorIntent.ACKNOWLEDGE_OBJECT_INTERACTION,
                interaction.confidence,
                interaction.object_id,
                "object interaction",
                0.65,
            )
        for expression in snapshot.expressions:
            if expression.cue is ExpressionCue.SMILE and expression.confidence >= 0.65:
                return SceneBehaviorDecision(
                    BehaviorIntent.SOCIAL_SMILE_ACK,
                    expression.confidence,
                    expression.face_track_id,
                    "visible smile cue; not an emotion inference",
                    0.5,
                )
        for change in snapshot.changes:
            if change.type is SceneChangeType.OBJECT_APPEARED:
                return SceneBehaviorDecision(
                    BehaviorIntent.GLANCE_AT_NEW_OBJECT,
                    change.confidence,
                    change.object_id,
                    "confirmed new object",
                    0.6,
                )
            return SceneBehaviorDecision(
                BehaviorIntent.CURIOUS_SCENE_CHANGE,
                change.confidence,
                change.object_id,
                "confirmed scene change",
                0.7,
            )
        active = [item for item in snapshot.objects if item.state is TrackState.CONFIRMED]
        if not active:
            return SceneBehaviorDecision(BehaviorIntent.RETURN_TO_USER, 0.55, None, "scene idle")
        return SceneBehaviorDecision(BehaviorIntent.IGNORE, 0.8, None, "ordinary stable scene")
