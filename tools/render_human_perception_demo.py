from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from vale.common.config import load_config
from vale.face.display import RobotFaceDisplay
from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionState,
    TrackingMode,
)
from vale.motion.visualizer import MotionVisualizer
from vale.perception.models import (
    ActivityState,
    GestureType,
    HumanObservation,
    HumanState,
    Landmark,
    ProviderMetrics,
)
from vale.perception.overlay import OverlaySettings, draw_human_overlay, draw_mini_skeleton
from vale.ui.motion_lab_window import MotionLabWindow


def render(path: Path) -> Path:
    config = load_config("config/default.yaml")
    observation = _observation()
    state = HumanState(
        ActivityState.STANDING,
        GestureType.RIGHT_HAND_RAISED,
        0.94,
        0.42,
        0.03,
        0.0,
    )
    camera = np.zeros((480, 640, 3), dtype=np.uint8)
    camera[:] = (38, 42, 48)
    camera = draw_human_overlay(
        camera,
        observation,
        state,
        (),
        OverlaySettings(),
        (0.42, -0.62),
    )
    face = RobotFaceDisplay(config.face)
    face.update(0.5, -0.5, True)
    face_frame = face.draw(now=0.0)
    visualizer = MotionVisualizer(config.motion, width=540, height=500)
    actual = HeadPose(94.0, 87.0)
    desired = HeadPose(98.0, 84.0)
    twin = visualizer.draw(actual, desired, face_frame)
    twin[10:185, 330:530] = draw_mini_skeleton(observation, state, 200, 175)
    motion = MotionState(
        desired,
        actual,
        HeadVelocity(8.0, -4.0),
        HeadAcceleration(32.0, -18.0),
        True,
    )
    window = object.__new__(MotionLabWindow)
    canvas = window.draw(
        camera,
        twin,
        motion,
        TrackingMode.VALE,
        "TRACKING",
        "LOCKED",
        (0.0, -0.72),
        False,
        True,
        False,
        state.activity.value,
        state.gesture.value,
        "RIGHT_HAND",
        ProviderMetrics(12.0, 39.0, 25.0, 66.0, 2, 29.8),
        "POSE mediapipe_tasks",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(path), canvas):
        raise RuntimeError(f"Could not write {path}")
    return path


def _observation() -> HumanObservation:
    points = {
        "nose": Landmark(0.50, 0.12),
        "left_eye": Landmark(0.48, 0.11),
        "right_eye": Landmark(0.52, 0.11),
        "left_ear": Landmark(0.45, 0.13),
        "right_ear": Landmark(0.55, 0.13),
        "left_shoulder": Landmark(0.40, 0.25),
        "right_shoulder": Landmark(0.60, 0.25),
        "left_elbow": Landmark(0.35, 0.43),
        "right_elbow": Landmark(0.69, 0.18),
        "left_wrist": Landmark(0.33, 0.59),
        "right_wrist": Landmark(0.76, 0.08),
        "left_hip": Landmark(0.44, 0.52),
        "right_hip": Landmark(0.56, 0.52),
        "left_knee": Landmark(0.44, 0.72),
        "right_knee": Landmark(0.56, 0.72),
        "left_ankle": Landmark(0.43, 0.94),
        "right_ankle": Landmark(0.57, 0.94),
    }
    return HumanObservation("person-1", 0.0, 0.94, 0.5, 0.53, 0.43, 0.82, 0.82, points)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a deterministic Human Lab screenshot")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/human-perception-lab-v1.png"),
    )
    args = parser.parse_args()
    print(render(args.output))


if __name__ == "__main__":
    main()
