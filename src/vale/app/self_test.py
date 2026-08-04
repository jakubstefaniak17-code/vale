from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml

from vale.common.config import load_config
from vale.face.display import RobotFaceDisplay
from vale.hardware.simulated import SimulatedHeadController
from vale.motion.models import FaceObservation, HeadPose
from vale.motion.tracker import FaceTracker
from vale.motion.visualizer import MotionVisualizer
from vale.vision.camera import OfflineCameraSource
from vale.vision.face_detector import build_face_detector


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify the VALE MVP installation")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/default.yaml"),
        help="Path to YAML configuration file",
    )
    return parser


def run_self_test(config_path: Path) -> list[str]:
    """Run deterministic checks that do not require a camera, GUI, ESP32 or network."""
    messages: list[str] = []
    config = load_config(config_path)
    messages.append("configuration: OK")

    # Confirm the critical runtime dependencies are importable and report versions.
    messages.append(f"OpenCV: {cv2.__version__}")
    messages.append(f"NumPy: {np.__version__}")
    messages.append(f"PyYAML: {yaml.__version__}")

    detector = build_face_detector(config.vision)
    blank = np.zeros((config.app.frame_height, config.app.frame_width, 3), dtype=np.uint8)
    if detector.detect_largest(blank) is not None:
        raise RuntimeError("face detector unexpectedly found a face in a blank frame")
    messages.append("face detector: OK")

    tracker = FaceTracker(config.motion)
    tracking = tracker.update(FaceObservation(0.5, -0.25), 0.0, 0.1)
    if not (
        config.motion.pan.minimum_deg
        <= tracking.pose.pan_deg
        <= config.motion.pan.maximum_deg
    ):
        raise RuntimeError("tracker produced an unsafe pan angle")
    if not (
        config.motion.tilt.minimum_deg
        <= tracking.pose.tilt_deg
        <= config.motion.tilt.maximum_deg
    ):
        raise RuntimeError("tracker produced an unsafe tilt angle")
    messages.append("safe tracker: OK")

    controller = SimulatedHeadController()
    controller.connect()
    controller.send_pose(tracking.pose)
    if controller.last_pose != tracking.pose:
        raise RuntimeError("simulated controller did not record the pose")
    controller.emergency_stop()
    controller.close()
    messages.append("simulated controller: OK")

    offline_camera = OfflineCameraSource(
        config.app.frame_width,
        config.app.frame_height,
        "self-test",
    )
    offline_camera.open()
    camera_frame = offline_camera.read()
    offline_camera.close()
    expected_camera_shape = (config.app.frame_height, config.app.frame_width, 3)
    if camera_frame.shape != expected_camera_shape:
        raise RuntimeError(
            f"offline camera returned {camera_frame.shape}, "
            f"expected {expected_camera_shape}"
        )
    messages.append("offline camera: OK")

    face = RobotFaceDisplay(config.face)
    face.update(0.4, -0.2, True)
    face_frame = face.draw(now=0.0)
    expected_face_shape = (config.face.window_height, config.face.window_width, 3)
    if face_frame.shape != expected_face_shape or not face_frame.any():
        raise RuntimeError("face renderer did not produce a valid frame")
    messages.append("face renderer: OK")

    visualizer = MotionVisualizer(config.motion)
    motion_frame = visualizer.draw(HeadPose(90.0, 90.0))
    if not motion_frame.any():
        raise RuntimeError("motion visualizer did not produce a valid frame")
    messages.append("motion visualizer: OK")
    return messages


def main() -> None:
    args = _parser().parse_args()
    try:
        messages = run_self_test(args.config)
    except Exception as exc:
        print(f"VALE SELF-TEST FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    print("VALE SELF-TEST PASSED")
    for message in messages:
        print(f"  - {message}")


if __name__ == "__main__":
    main()
