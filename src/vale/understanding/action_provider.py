from __future__ import annotations

from typing import Protocol

from vale.perception.models import ActivityState, GestureType, HumanState
from vale.understanding.models import (
    ActionType,
    Evidence,
    EvidenceSource,
    KnowledgeLevel,
    RecognizedAction,
)
from vale.understanding.temporal_features import TemporalFeatures


class ActionRecognitionProvider(Protocol):
    name: str
    available: bool

    def recognize(self, features: TemporalFeatures, fast_state: HumanState) -> RecognizedAction: ...

    def close(self) -> None: ...


class TemporalRuleActionProvider:
    """Lightweight deterministic temporal baseline with no new runtime dependency."""

    name = "temporal-rules-v1"
    available = True

    def recognize(self, features: TemporalFeatures, fast_state: HumanState) -> RecognizedAction:
        action, confidence, facts = self._classify(features, fast_state)
        evidence = tuple(
            Evidence(fact, EvidenceSource.TEMPORAL_MODEL, confidence, KnowledgeLevel.ACTION)
            for fact in facts
        )
        return RecognizedAction(action, confidence, features.timestamp, evidence, self.name)

    def close(self) -> None:
        return None

    def _classify(
        self, features: TemporalFeatures, fast_state: HumanState
    ) -> tuple[ActionType, float, tuple[str, ...]]:
        if features.sample_count < 2 or features.pose_confidence < 0.35:
            return ActionType.UNKNOWN, 0.0, ("insufficient temporal pose evidence",)
        activity, gesture = fast_state.activity, fast_state.gesture
        if (
            gesture in {GestureType.WAVE_LEFT, GestureType.WAVE_RIGHT}
            or max(features.wrist_periodicity_left, features.wrist_periodicity_right) >= 2
        ):
            return ActionType.WAVING, 0.9, ("repeated lateral wrist direction changes",)
        if gesture in {
            GestureType.POINTING_LEFT,
            GestureType.POINTING_RIGHT,
            GestureType.POINTING_FORWARD,
        }:
            return ActionType.POINTING, 0.88, ("extended arm and pointing hand geometry",)
        if gesture is GestureType.BOTH_HANDS_RAISED:
            return ActionType.BOTH_HANDS_RAISED, 0.9, ("both wrists above shoulders",)
        if activity is ActivityState.TRANSITION_TO_STAND:
            return ActionType.STANDING_UP, 0.88, ("body centroid rose across temporal window",)
        if activity is ActivityState.TRANSITION_TO_SIT:
            return ActionType.SITTING_DOWN, 0.88, ("body centroid lowered across temporal window",)
        if activity is ActivityState.WALKING:
            return ActionType.WALKING, 0.86, ("sustained body translation",)
        near_mouth = min(features.wrist_to_mouth_left, features.wrist_to_mouth_right)
        near_head = min(features.wrist_to_head_left, features.wrist_to_head_right)
        wrist_speed = max(features.wrist_velocity_left, features.wrist_velocity_right)
        if near_mouth < 0.18 and wrist_speed > 0.035:
            return ActionType.HAND_TO_MOUTH, 0.76, ("wrist approached mouth region",)
        if near_head < 0.25 and wrist_speed > 0.03:
            return ActionType.HAND_TO_FACE, 0.72, ("wrist approached head region",)
        if (
            features.elbow_angle_left > 150.0 or features.elbow_angle_right > 150.0
        ) and wrist_speed > 0.12:
            return ActionType.REACHING, 0.7, ("arm extension with wrist motion",)
        shoulders_high = features.hand_distance > 0.75
        if shoulders_high and features.symmetry > 0.75 and features.motion_energy > 0.05:
            return ActionType.STRETCHING, 0.64, ("symmetric wide arm movement",)
        if fast_state.activity in {
            ActivityState.SITTING,
            ActivityState.STANDING,
            ActivityState.STATIONARY,
        }:
            if 0.015 < wrist_speed < 0.18 and features.centroid_speed < 0.04:
                return (
                    ActionType.WORKING_AT_DESK_MOTION,
                    0.62,
                    ("localized hand motion with stable torso",),
                )
            return ActionType.IDLE, 0.82, ("stable torso and low motion energy",)
        return (
            ActionType.UNKNOWN,
            min(0.6, features.motion_energy * 2.0),
            ("movement does not match a reliable temporal rule",),
        )


class DisabledActionRecognitionProvider:
    name = "disabled"
    available = False

    def recognize(self, features: TemporalFeatures, fast_state: HumanState) -> RecognizedAction:
        del fast_state
        return RecognizedAction(ActionType.UNKNOWN, 0.0, features.timestamp, provider=self.name)

    def close(self) -> None:
        return None
