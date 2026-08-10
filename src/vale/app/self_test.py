from __future__ import annotations

import argparse
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import yaml

from vale.common.config import load_config
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.conversation.providers import ScriptedLanguageModelProvider
from vale.face.display import RobotFaceDisplay
from vale.hardware.simulated import SimulatedHeadController
from vale.memory.store import ConversationMemoryStore
from vale.motion.models import FaceObservation, HeadPose
from vale.motion.tracker import FaceTracker
from vale.motion.visualizer import MotionVisualizer
from vale.perception.activity import ActivityInterpreter
from vale.perception.history import HumanMotionHistory
from vale.perception.models import HumanObservation, Landmark
from vale.scene.context import build_context_packet
from vale.scene.pipeline import SceneUnderstandingPipeline
from vale.scene.providers import ApproximateRelativeDepthProvider, DisabledObjectDetector
from vale.understanding.action_provider import TemporalRuleActionProvider
from vale.understanding.models import ActionType
from vale.understanding.semantic_vision import DisabledSemanticVisionProvider, SemanticVisionWorker
from vale.understanding.worker import UnderstandingPipeline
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
        config.motion.pan.minimum_deg <= tracking.pose.pan_deg <= config.motion.pan.maximum_deg
    ):
        raise RuntimeError("tracker produced an unsafe pan angle")
    if not (
        config.motion.tilt.minimum_deg <= tracking.pose.tilt_deg <= config.motion.tilt.maximum_deg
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
            f"offline camera returned {camera_frame.shape}, expected {expected_camera_shape}"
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

    human = HumanObservation(
        "self-test-person",
        0.0,
        1.0,
        0.5,
        0.55,
        0.4,
        0.8,
        0.8,
        {
            "left_shoulder": Landmark(0.42, 0.25),
            "right_shoulder": Landmark(0.58, 0.25),
            "left_hip": Landmark(0.46, 0.52),
            "right_hip": Landmark(0.54, 0.52),
            "left_knee": Landmark(0.46, 0.72),
            "right_knee": Landmark(0.54, 0.72),
            "left_ankle": Landmark(0.46, 0.94),
            "right_ankle": Landmark(0.54, 0.94),
        },
    )
    interpreter = ActivityInterpreter(HumanMotionHistory())
    interpreter.update(human, 0.0)
    state = interpreter.update(
        HumanObservation(
            human.person_id,
            0.4,
            human.confidence,
            human.body_center_x,
            human.body_center_y,
            human.body_width,
            human.body_height,
            human.apparent_scale,
            human.landmarks,
        ),
        0.4,
    )
    if state.activity.value != "STANDING":
        raise RuntimeError("human activity interpreter did not stabilize standing")
    messages.append("human perception core: OK")
    understanding = UnderstandingPipeline(
        TemporalRuleActionProvider(),
        SemanticVisionWorker(DisabledSemanticVisionProvider()),
    )
    understanding.update(human, state, 0.0)
    cognitive = understanding.update(human, state, 0.4)
    understanding.close()
    if cognitive.state.primary_action.type not in {ActionType.IDLE, ActionType.UNKNOWN}:
        raise RuntimeError("human understanding core returned an invalid baseline action")
    messages.append("human understanding core: OK")
    scene = SceneUnderstandingPipeline(
        DisabledObjectDetector(),
        ApproximateRelativeDepthProvider(),
    )
    scene_snapshot = scene.update(blank, 1.0, human)
    private_snapshot = scene.update(blank, 1.1, human, privacy=True)
    scene.close()
    if scene_snapshot.objects or not private_snapshot.privacy_active:
        raise RuntimeError("scene fallback/privacy core returned an invalid state")
    messages.append("scene understanding core: OK")
    scripted = {
        "speech_text": "Widzę bezpieczny lokalny kontekst.",
        "response_type": "SHORT",
        "semantic_reaction": "ACKNOWLEDGE",
        "reaction_strength": 0.3,
        "gaze_intent": "USER_FACE",
        "gaze_target_id": None,
        "memory_proposals": [],
        "confidence": 0.9,
    }
    with tempfile.TemporaryDirectory(prefix="vale-self-test-") as directory:
        memory = ConversationMemoryStore(Path(directory) / "memory.sqlite3")
        conversation = ConversationOrchestrator(
            ScriptedLanguageModelProvider(scripted),
            memory,
        )
        packet = build_context_packet(scene_snapshot)
        response = conversation.process("Co widzisz?", packet)
        private = conversation.process(
            "Co widzisz?",
            replace(packet, privacy_active=True),
        )
        memory.close()
    if not response.speech_text or private.gaze_intent.value != "NEUTRAL":
        raise RuntimeError("conversation contract/privacy returned an invalid state")
    messages.append("conversation contract/privacy: OK")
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
