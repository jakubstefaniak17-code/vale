from __future__ import annotations

from dataclasses import replace

from tests.human_factory import human_observation
from vale.perception.models import Landmark
from vale.scene.graph import SceneGraphBuilder
from vale.scene.models import (
    BoundingBox,
    InteractionType,
    ObjectMobility,
    RelationType,
    RelativeDepth,
    SceneObject,
    TrackState,
)
from vale.scene.reasoning import (
    HumanObjectInteractionEngine,
    PointingResolver,
    SceneChangeDetector,
)


def scene_object(
    object_id: str,
    label: str,
    box: BoundingBox,
    depth: RelativeDepth = RelativeDepth.MID,
) -> SceneObject:
    return SceneObject(
        object_id,
        label,
        0.9,
        box,
        1.0,
        1.0,
        3,
        TrackState.CONFIRMED,
        depth,
        0.7,
        ObjectMobility.MOVABLE,
    )


def test_graph_contains_spatial_and_zone_relations() -> None:
    cup = scene_object("cup-001", "cup", BoundingBox(0.2, 0.3, 0.1, 0.1), RelativeDepth.NEAR)
    laptop = scene_object(
        "laptop-001", "laptop", BoundingBox(0.65, 0.55, 0.2, 0.2), RelativeDepth.FAR
    )
    graph = SceneGraphBuilder().build((cup, laptop), 2.0, ("person-1",))
    types = {edge.type for edge in graph.edges}
    assert {RelationType.LEFT_OF, RelationType.ABOVE, RelationType.IN_FRONT_OF}.issubset(types)
    assert sum(edge.type is RelationType.INSIDE for edge in graph.edges) == 2


def test_pointing_ray_hits_object_and_falls_back_to_direction() -> None:
    human = human_observation(1.0, left_wrist=(0.48, 0.5))
    points = dict(human.landmarks)
    points["left_elbow"] = Landmark(0.35, 0.5)
    points["left_index"] = Landmark(0.65, 0.5)
    human = replace(human, landmarks=points)
    target = scene_object("cup-001", "cup", BoundingBox(0.72, 0.44, 0.14, 0.14))
    ray = PointingResolver().resolve(human, (target,), 1.0)[0]
    assert ray.target_object_id == "cup-001"
    assert ray.fallback_direction == "right"


def test_interaction_requires_temporal_confirmation() -> None:
    human = human_observation(1.0, right_wrist=(0.70, 0.52))
    cup = scene_object("cup-001", "cup", BoundingBox(0.66, 0.48, 0.08, 0.1))
    engine = HumanObjectInteractionEngine(confirmation_frames=2)
    assert engine.update(human, (cup,), 1.0) == ()
    interaction = engine.update(human, (cup,), 1.1)[0]
    assert interaction.type is InteractionType.TOUCHING
    assert interaction.evidence_frames == 2


def test_scene_changes_require_confirmation_and_ignore_single_frame_jitter() -> None:
    detector = SceneChangeDetector(confirmation_frames=2, movement_threshold=0.1)
    cup = scene_object("cup-001", "cup", BoundingBox(0.2, 0.3, 0.1, 0.1))
    assert detector.update((cup,), 1.0) == ()
    appeared = detector.update((cup,), 1.1)
    assert appeared[0].description == "cup appeared"
    jitter = replace(cup, box=BoundingBox(0.21, 0.3, 0.1, 0.1))
    assert detector.update((jitter,), 1.2) == ()
    moved = replace(cup, box=BoundingBox(0.5, 0.3, 0.1, 0.1))
    assert detector.update((moved,), 1.3) == ()
    confirmed_move = detector.update((moved,), 1.4)
    assert confirmed_move[0].description == "cup moved"
