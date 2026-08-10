from __future__ import annotations

import argparse
import time
from pathlib import Path

import cv2
import numpy as np

from vale.common.config import load_config
from vale.conversation.models import (
    CognitiveResponse,
    ConversationSnapshot,
    ConversationState,
    GazeIntent,
    LanguageModelMetrics,
    ProviderHealth,
    ResponseType,
    SemanticReaction,
)
from vale.conversation.nonverbal import (
    ConversationPhase,
    HeadGestureIntent,
    NonverbalPlan,
)
from vale.face.models import FaceIntent, FacePriority
from vale.motion.models import HeadAcceleration, HeadPose, HeadVelocity, MotionState, TrackingMode
from vale.motion.visualizer import MotionVisualizer
from vale.perception.models import ProviderMetrics
from vale.scene.local_ai_runtime import LocalAIDebugMode, LocalAIStatus, gpu_status
from vale.scene.models import SceneSnapshot
from vale.ui.motion_lab_window import MotionLabWindow
from vale.vision.camera_selection import read_camera_index


def _frame(camera_index: int) -> np.ndarray:
    camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    try:
        for _ in range(20):
            ok, frame = camera.read()
            if ok:
                return frame
            time.sleep(0.05)
    finally:
        camera.release()
    fallback = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.putText(fallback, "CAMERA FRAME UNAVAILABLE", (120, 240), 0, 0.7, (90, 90, 230), 2)
    return fallback


def _privacy_safe_frame() -> np.ndarray:
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    for row in range(frame.shape[0]):
        frame[row, :] = (32 + row // 12, 38 + row // 16, 48 + row // 20)
    cv2.rectangle(frame, (74, 90), (240, 390), (70, 82, 94), 3)
    cv2.circle(frame, (158, 165), 42, (110, 130, 150), -1)
    cv2.rectangle(frame, (115, 210), (202, 350), (95, 115, 138), -1)
    cv2.rectangle(frame, (335, 175), (545, 335), (75, 92, 110), 3)
    cv2.putText(frame, "PRIVACY-SAFE GUI EVIDENCE", (120, 440), 0, 0.65, (90, 220, 245), 2)
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a VALE 0.7 conversation screenshot")
    parser.add_argument("--camera", type=int)
    parser.add_argument("--live-camera", action="store_true")
    parser.add_argument(
        "--output", type=Path, default=Path("docs/assets/conversation_v070_gui.png")
    )
    args = parser.parse_args()
    config = load_config("config/default.yaml")
    selected = read_camera_index() if args.camera is None else args.camera
    camera = (
        _frame(0 if selected is None else selected) if args.live_camera else _privacy_safe_frame()
    )
    pose = HeadPose(93.5, 88.0)
    desired = HeadPose(96.0, 87.0)
    motion = MotionState(
        desired,
        pose,
        HeadVelocity(7.2, -2.1),
        HeadAcceleration(18.0, -8.0),
        True,
    )
    twin = MotionVisualizer(config.motion, width=540, height=500).draw(pose, desired)
    gpu_name, used, total = gpu_status()
    local_ai = LocalAIStatus(
        LocalAIDebugMode.FULL_LOCAL_AI,
        "depth-anything-v2-small",
        gpu_name,
        used,
        total,
        0,
        "depth",
        66.0,
        depth_status="AI",
        grounding_status="READY",
        vlm_status="READY",
        vram_budget_mb=config.scene.vram_budget_mb,
    )
    scene = SceneSnapshot(
        timestamp=time.monotonic(),
        provider_name="EfficientDet + Depth Anything V2",
        provider_available=True,
    )
    response = CognitiveResponse(
        "Widzę kubek i telefon na biurku. Trzymasz kubek.",
        ResponseType.SHORT,
        SemanticReaction.ACKNOWLEDGE,
        0.55,
        GazeIntent.OBJECT,
        "cup-1",
        (),
        0.93,
    )
    conversation = ConversationSnapshot(
        state=ConversationState.SPEAKING,
        user_text="Co teraz widzisz i co trzymam?",
        response=response,
        context_summary="person=True, objects=2, events=1, memories=1, uncertainty=low",
        model_health=ProviderHealth(True, "Qwen3-4B-Q4_K_M.gguf", "CUDA/llama.cpp"),
        llm_metrics=LanguageModelMetrics(
            model="Qwen3-4B-Q4_K_M.gguf",
            device="CUDA/llama.cpp",
            total_latency_ms=6965.0,
            tokens_per_second=11.5,
            vram_mb=4372,
        ),
        stt_status="READY",
        tts_status="READY",
        memory_mode="ON",
    )
    nonverbal = NonverbalPlan(
        SemanticReaction.ACKNOWLEDGE,
        FaceIntent(
            left_brow=0.08,
            right_brow=0.08,
            strength=0.55,
            priority=FacePriority.SPEAKING,
            source="conversation-reaction",
            expires_at=time.monotonic() + 10.0,
        ),
        HeadGestureIntent.NOD_MICRO,
        ConversationPhase.SPEAKING,
        "semantic reaction accepted",
        3.2,
        ("brows", "head_gesture"),
    )
    window = object.__new__(MotionLabWindow)
    canvas = window.draw(
        camera,
        twin,
        motion,
        TrackingMode.VALE,
        "TRACKING",
        "STABLE",
        (0.08, -0.04),
        False,
        True,
        False,
        "STATIONARY",
        "NONE",
        "USER_FACE",
        ProviderMetrics(12.0, 14.0, 8.0, 29.0, 1, 20.0),
        "POSE mediapipe_tasks",
        scene=scene,
        local_ai=local_ai,
        conversation=conversation,
        nonverbal=nonverbal,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.output), canvas):
        raise RuntimeError(f"could not write {args.output}")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
