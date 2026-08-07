from __future__ import annotations

from vale.perception.models import (
    AttentionTargetType,
    GestureType,
    HumanAttentionTarget,
    HumanObservation,
    HumanState,
    Landmark,
)


class HumanAttentionSelector:
    """Eyes-first target selection; head remains anchored to face/torso."""

    def __init__(self, gesture_focus_seconds: float = 0.65, hand_head_weight: float = 0.22) -> None:
        self.gesture_focus_seconds = gesture_focus_seconds
        self.hand_head_weight = hand_head_weight
        self._gesture_until = float("-inf")
        self._gesture_point: Landmark | None = None
        self._gesture_type = AttentionTargetType.NONE

    def select(
        self,
        observation: HumanObservation | None,
        state: HumanState,
        now: float,
    ) -> HumanAttentionTarget | None:
        if observation is None:
            self.clear()
            return None
        anchor_type, anchor = self._anchor(observation)
        if anchor is None:
            return None
        gesture_type, gesture_point = self._gesture_target(observation, state.gesture)
        if gesture_point is not None:
            self._gesture_until = now + self.gesture_focus_seconds
            self._gesture_point = gesture_point
            self._gesture_type = gesture_type
        if self._gesture_point is not None and now <= self._gesture_until:
            gaze = self._gesture_point
            head_x = anchor.x + self.hand_head_weight * (gaze.x - anchor.x)
            head_y = anchor.y + self.hand_head_weight * (gaze.y - anchor.y)
            return HumanAttentionTarget(
                self._gesture_type,
                _error(gaze.x),
                _error(gaze.y),
                _error(head_x),
                _error(head_y),
                min(observation.confidence, gaze.confidence),
            )
        return HumanAttentionTarget(
            anchor_type,
            _error(anchor.x),
            _error(anchor.y),
            _error(anchor.x),
            _error(anchor.y),
            observation.confidence,
        )

    def clear(self) -> None:
        self._gesture_until = float("-inf")
        self._gesture_point = None
        self._gesture_type = AttentionTargetType.NONE

    @staticmethod
    def _anchor(
        observation: HumanObservation,
    ) -> tuple[AttentionTargetType, Landmark | None]:
        if observation.face_center is not None:
            return AttentionTargetType.FACE, observation.face_center
        if observation.head_center is not None:
            return AttentionTargetType.HEAD, observation.head_center
        if observation.torso_center is not None:
            return AttentionTargetType.UPPER_TORSO, observation.torso_center
        return (
            AttentionTargetType.BODY_CENTER,
            Landmark(observation.body_center_x, observation.body_center_y),
        )

    @staticmethod
    def _gesture_target(
        observation: HumanObservation,
        gesture: GestureType,
    ) -> tuple[AttentionTargetType, Landmark | None]:
        if gesture in {
            GestureType.LEFT_HAND_RAISED,
            GestureType.WAVE_LEFT,
            GestureType.POINTING_LEFT,
        }:
            return AttentionTargetType.LEFT_HAND, observation.point("left_wrist")
        if gesture in {
            GestureType.RIGHT_HAND_RAISED,
            GestureType.WAVE_RIGHT,
            GestureType.POINTING_RIGHT,
            GestureType.POINTING_FORWARD,
        }:
            return AttentionTargetType.RIGHT_HAND, observation.point("right_wrist")
        if gesture is GestureType.BOTH_HANDS_RAISED:
            left = observation.point("left_wrist")
            right = observation.point("right_wrist")
            if left is not None and right is not None:
                return AttentionTargetType.LEFT_HAND, Landmark(
                    (left.x + right.x) / 2.0,
                    (left.y + right.y) / 2.0,
                    visibility=min(left.visibility, right.visibility),
                    presence=min(left.presence, right.presence),
                )
        return AttentionTargetType.NONE, None


def _error(value: float) -> float:
    return max(-1.0, min(1.0, value * 2.0 - 1.0))
