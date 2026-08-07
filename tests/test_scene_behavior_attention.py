from __future__ import annotations

from vale.perception.models import AttentionTargetType
from vale.scene.attention import RoomScanSequence, SceneAttentionAdapter
from vale.scene.behavior import SceneBehaviorPolicy
from vale.scene.models import (
    BoundingBox,
    ObjectMobility,
    PointingRay,
    SceneObject,
    SceneSnapshot,
    TrackState,
)
from vale.scene.world_model import WorldModelV3
from vale.understanding.models import BehaviorIntent, HumanUnderstandingState


def target_object() -> SceneObject:
    return SceneObject(
        "cup-001",
        "cup",
        0.9,
        BoundingBox(0.7, 0.4, 0.1, 0.1),
        1.0,
        1.0,
        4,
        TrackState.CONFIRMED,
        mobility=ObjectMobility.MOVABLE,
    )


def test_pointing_becomes_safe_attention_target_not_motion_command() -> None:
    snapshot = SceneSnapshot(
        timestamp=1.0,
        objects=(target_object(),),
        pointing=(PointingRay("person-1", 1.0, (0.5, 0.5), (1.0, 0.0), 0.9, "cup-001"),),
    )
    decision = SceneBehaviorPolicy().decide(snapshot, 1.0)
    assert decision.intent is BehaviorIntent.LOOK_AT_POINTED_OBJECT
    target = SceneAttentionAdapter().select(decision, snapshot)
    assert target is not None
    assert target.type is AttentionTargetType.POINTING_TARGET
    assert target.gaze_x > 0.0


def test_privacy_and_emergency_dominate_scene_reaction() -> None:
    snapshot = SceneSnapshot(objects=(target_object(),))
    policy = SceneBehaviorPolicy()
    assert policy.decide(snapshot, 1.0, privacy=True).intent is BehaviorIntent.IGNORE
    assert policy.decide(snapshot, 2.0, emergency=True).intent is BehaviorIntent.IGNORE


def test_room_scan_is_bounded_left_front_right_front() -> None:
    scan = RoomScanSequence(dwell_seconds=1.0)
    scan.start(10.0)
    assert [scan.target(time).zone_id for time in (10.0, 11.0, 12.0, 13.0)] == [
        "left",
        "front",
        "right",
        "front",
    ]
    assert scan.target(14.0) is None


def test_world_model_fuses_state_and_privacy_removes_scene_attention() -> None:
    snapshot = SceneSnapshot(objects=(target_object(),))
    policy = SceneBehaviorPolicy()
    decision = policy.decide(snapshot, 1.0)
    target = SceneAttentionAdapter().select(decision, snapshot)
    world = WorldModelV3()
    state = world.update(1.0, HumanUnderstandingState(), snapshot, decision, target)
    assert state.scene.objects
    private = world.update(2.0, state.human, snapshot, decision, target, privacy=True)
    assert private.privacy_active and not private.scene.objects and private.attention is None
