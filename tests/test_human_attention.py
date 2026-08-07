from __future__ import annotations

from tests.human_factory import human_observation
from vale.motion.models import MotionCommand
from vale.perception.attention import HumanAttentionSelector
from vale.perception.models import AttentionTargetType, GestureType, HumanState


def test_face_lost_but_body_visible_keeps_attention() -> None:
    selector = HumanAttentionSelector()
    target = selector.select(
        human_observation(0.0, include_face=False),
        HumanState(),
        0.0,
    )
    assert target is not None
    assert target.type is AttentionTargetType.UPPER_TORSO


def test_gesture_moves_eyes_more_than_head_and_returns_to_face() -> None:
    selector = HumanAttentionSelector(gesture_focus_seconds=0.5)
    observation = human_observation(0.0, right_wrist=(0.9, 0.15))
    gesture = HumanState(gesture=GestureType.RIGHT_HAND_RAISED)
    target = selector.select(observation, gesture, 0.0)
    assert target is not None and target.type is AttentionTargetType.RIGHT_HAND
    assert abs(target.gaze_x) > abs(target.head_x)
    returned = selector.select(observation, HumanState(), 0.8)
    assert returned is not None and returned.type is AttentionTargetType.FACE


def test_gesture_never_creates_motion_command_directly() -> None:
    target = HumanAttentionSelector().select(
        human_observation(0.0, left_wrist=(0.1, 0.1)),
        HumanState(gesture=GestureType.LEFT_HAND_RAISED),
        0.0,
    )
    assert target is not None
    assert not isinstance(target, MotionCommand)
