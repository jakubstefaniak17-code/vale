from __future__ import annotations

from tests.test_tracker import motion_config
from vale.attention.controller import AttentionController
from vale.face.gaze import EyeHeadCoordinator
from vale.hardware.simulator import SimulatorActuator
from vale.motion.dispatch import plan_and_dispatch
from vale.motion.models import FaceObservation, HeadPose, TrackingMode
from vale.motion.planner import MotionPlanner
from vale.motion.tracking_controller import HeadTrackingController
from vale.scene.social_presence import (
    AttentionManager,
    UnifiedAttentionTarget,
    UnifiedAttentionTargetType,
)


def candidate(
    kind: UnifiedAttentionTargetType,
    target_id: str | None,
    x: float,
    confidence: float,
    expires: float,
) -> UnifiedAttentionTarget:
    return UnifiedAttentionTarget(kind, target_id, x, 0.0, confidence, expires, kind.value)


def test_face_appears_and_small_movement_uses_eyes_only() -> None:
    selected = AttentionManager().select(
        (candidate(UnifiedAttentionTargetType.USER_FACE, "person-1", 0.1, 0.9, 2.0),),
        0.0,
    )
    assert selected.type is UnifiedAttentionTargetType.USER_FACE
    attention = AttentionController(stability_delay_s=0.2, head_threshold=0.18)
    tracker = HeadTrackingController(motion_config())
    observation = FaceObservation(0.1, 0.0)
    decision = attention.update(observation, 0.0, TrackingMode.VALE)
    decision = attention.update(observation, 0.3, TrackingMode.VALE)
    pose, error_x, error_y = tracker.update(
        observation, decision.should_move_head, TrackingMode.VALE
    )
    gaze = EyeHeadCoordinator().update(error_x, error_y, False)
    assert pose == HeadPose(90, 90)
    assert gaze.x > 0.0


def test_large_sustained_face_movement_reaches_canonical_motion_dispatch() -> None:
    config = motion_config()
    attention = AttentionController(stability_delay_s=0.2, head_threshold=0.18)
    tracker = HeadTrackingController(config)
    observation = FaceObservation(0.7, 0.0)
    attention.update(observation, 0.0, TrackingMode.VALE)
    decision = attention.update(observation, 0.3, TrackingMode.VALE)
    desired, _, _ = tracker.update(observation, decision.should_move_head, TrackingMode.VALE)
    actuator = SimulatorActuator(config)
    actuator.connect()
    motion, command = plan_and_dispatch(
        MotionPlanner(config), actuator, desired, 0.3, 0.1, allow_motion=True
    )
    assert decision.should_move_head
    assert desired.pan_deg > config.pan.neutral_deg
    assert command is not None and actuator.last_command == command
    assert motion.actual_pose.pan_deg > config.pan.neutral_deg


def test_wave_pointing_held_and_new_object_have_bounded_social_priority() -> None:
    manager = AttentionManager()
    face = candidate(UnifiedAttentionTargetType.USER_FACE, "person-1", 0.0, 0.95, 5.0)
    wave = candidate(UnifiedAttentionTargetType.USER_HAND_RIGHT, "hand-right", 0.4, 0.8, 1.0)
    assert manager.select((face, wave), 0.0).type is UnifiedAttentionTargetType.USER_HAND_RIGHT
    pointed = candidate(UnifiedAttentionTargetType.POINTED_OBJECT, "cup-1", 0.7, 0.8, 1.0)
    assert manager.select((face, pointed), 0.1).target_id == "cup-1"
    held = candidate(UnifiedAttentionTargetType.HELD_OBJECT, "cup-1", 0.5, 0.8, 1.0)
    assert AttentionManager().select(
        (face, held), 0.2
    ).type is UnifiedAttentionTargetType.HELD_OBJECT
    new = candidate(UnifiedAttentionTargetType.NEW_OBJECT, "phone-1", -0.5, 0.8, 1.0)
    assert AttentionManager().select(
        (face, new), 0.3
    ).type is UnifiedAttentionTargetType.NEW_OBJECT
    assert manager.select((face,), 1.1).type is UnifiedAttentionTargetType.USER_FACE


def test_privacy_or_estop_prevents_any_command_from_reaching_actuator() -> None:
    config = motion_config()
    actuator = SimulatorActuator(config)
    actuator.connect()
    planner = MotionPlanner(config)
    motion, command = plan_and_dispatch(
        planner,
        actuator,
        HeadPose(110, 100),
        1.0,
        0.1,
        allow_motion=False,
    )
    assert command is None and actuator.last_command is None
    assert not motion.moving
