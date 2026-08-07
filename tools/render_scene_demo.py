from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vale.common.config import load_config  # noqa: E402
from vale.motion.models import (  # noqa: E402
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionState,
    TrackingMode,
)
from vale.motion.visualizer import MotionVisualizer  # noqa: E402
from vale.perception.overlay import OverlaySettings  # noqa: E402
from vale.scene.graph import SceneGraphBuilder  # noqa: E402
from vale.scene.models import (  # noqa: E402
    BoundingBox,
    ExpressionCue,
    ExpressionEvent,
    ObjectMobility,
    PointingRay,
    RelativeDepth,
    SceneChange,
    SceneChangeType,
    SceneObject,
    SceneSnapshot,
    TrackState,
)
from vale.scene.overlay import draw_scene_overlay  # noqa: E402
from vale.ui.motion_lab_window import MotionLabWindow  # noqa: E402
from vale.understanding.models import (  # noqa: E402
    ActionType,
    BehaviorIntent,
    HumanUnderstandingState,
    RecognizedAction,
)


def main() -> None:
    config = load_config(ROOT / "config/default.yaml")
    camera = np.zeros((480, 640, 3), dtype=np.uint8)
    camera[:] = (34, 38, 46)
    cv2.rectangle(camera, (0, 320), (640, 480), (55, 45, 35), -1)
    cv2.putText(camera, "SYNTHETIC V3 DEMO", (360, 30), 0, 0.65, (210, 220, 230), 2)
    objects = (
        _object("laptop-001", "laptop", BoundingBox(0.16, 0.40, 0.32, 0.28), RelativeDepth.MID),
        _object("cup-001", "cup", BoundingBox(0.65, 0.53, 0.10, 0.18), RelativeDepth.NEAR),
        _object("book-001", "book", BoundingBox(0.48, 0.68, 0.20, 0.10), RelativeDepth.NEAR),
    )
    graph = SceneGraphBuilder().build(objects, 42.0, ("person-1",))
    snapshot = SceneSnapshot(
        42.0,
        objects,
        graph=graph,
        pointing=(PointingRay("person-1", 42.0, (0.45, 0.55), (0.95, 0.10), 0.88, "cup-001"),),
        expressions=(ExpressionEvent(42.0, "face-1", ExpressionCue.SMILE, 0.78, 0.4, 0.65),),
        changes=(
            SceneChange(
                "change-00001",
                42.0,
                SceneChangeType.OBJECT_APPEARED,
                "book-001",
                0.8,
                "book appeared",
                2,
            ),
        ),
        provider_name="mediapipe-efficientdet-lite0",
        provider_available=True,
    )
    camera = draw_scene_overlay(
        camera,
        snapshot,
        OverlaySettings(depth=True, relations=True, pointing=True, expressions=True),
    )
    twin = MotionVisualizer(config.motion, width=540, height=500).draw(HeadPose(99.0, 87.0))
    motion = MotionState(
        HeadPose(99.0, 87.0),
        HeadPose(98.5, 87.5),
        HeadVelocity(4.0, -2.0),
        HeadAcceleration(10.0, -5.0),
        True,
    )
    understanding = HumanUnderstandingState(
        person_id="person-1",
        primary_action=RecognizedAction(ActionType.POINTING, 0.88),
        action_confidence=0.88,
        behavior_intent=BehaviorIntent.LOOK_AT_POINTED_OBJECT,
        attention_target_candidate="cup-001",
    )
    window = object.__new__(MotionLabWindow)
    canvas = window.draw(
        camera,
        twin,
        motion,
        TrackingMode.VALE,
        "TRACKING",
        "POINTING_TARGET",
        (0.70, 0.62),
        False,
        True,
        False,
        "STANDING",
        "POINTING_RIGHT",
        "POINTING_TARGET",
        provider_status="POSE + OBJECTS",
        understanding=understanding,
        scene=snapshot,
    )
    output = ROOT / "docs/assets/v3-scene-world-understanding-demo.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output), canvas):
        raise RuntimeError("failed to write demo screenshot")
    print(output)


def _object(
    object_id: str, label: str, box: BoundingBox, depth: RelativeDepth
) -> SceneObject:
    return SceneObject(
        object_id,
        label,
        0.9,
        box,
        40.0,
        42.0,
        12,
        TrackState.CONFIRMED,
        depth,
        0.75,
        ObjectMobility.MOVABLE,
        zone_id="front",
        provider="mediapipe-efficientdet-lite0",
    )


if __name__ == "__main__":
    main()
