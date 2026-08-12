from __future__ import annotations

import argparse
import contextlib
import importlib.util
import logging
import time
from collections import deque
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import yaml

from vale.attention.controller import AttentionController
from vale.audio.providers import (
    FasterWhisperSTTProvider,
    PiperSpeechSynthesisProvider,
    SoundDeviceAudioInputProvider,
    TextOnlySpeechSynthesisProvider,
)
from vale.audio.vad import EnergyVoiceActivityDetector
from vale.behavior.states import SystemState
from vale.common.config import MotionConfig, ValeConfig, load_config
from vale.conversation.local_llm import LlamaCppLanguageModelProvider
from vale.conversation.memory_policy import MemoryPolicy
from vale.conversation.nonverbal import HeadGestureIntent, NonverbalBehaviorPlanner
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.conversation.providers import UnavailableLanguageModelProvider
from vale.conversation.runtime import ConversationRuntime
from vale.face.arbitration import FaceIntentArbiter
from vale.face.display import RobotFaceDisplay
from vale.face.gaze import EyeHeadCoordinator
from vale.hardware.actuator import Actuator
from vale.hardware.esp32_serial import SerialESP32Actuator
from vale.hardware.simulator import SimulatorActuator
from vale.memory.store import ConversationMemoryStore
from vale.motion.dispatch import plan_and_dispatch
from vale.motion.gestures import HeadGestureController
from vale.motion.models import FaceObservation, MotionState, TrackingMode
from vale.motion.planner import MotionPlanner
from vale.motion.tracking_controller import HeadTrackingController
from vale.motion.visualizer import MotionVisualizer
from vale.perception.models import (
    AttentionTargetType,
    HumanAttentionTarget,
    HumanObservation,
    HumanState,
)
from vale.perception.overlay import (
    OverlaySettings,
    draw_human_overlay,
    draw_mini_skeleton,
)
from vale.perception.provider import build_human_pose_provider
from vale.perception.worker import HumanPerceptionWorker
from vale.scene.attention import SceneAttentionAdapter
from vale.scene.behavior import SceneBehaviorPolicy
from vale.scene.context import build_unified_context_packet
from vale.scene.expressions import (
    DisabledFacialExpressionProvider,
    MediaPipeBlendshapeProvider,
)
from vale.scene.local_ai import DepthAnythingV2Provider, GroundingDINOProvider, SmolVLM2Provider
from vale.scene.local_ai_runtime import LocalAIController, LocalAIDebugMode
from vale.scene.memory import SceneMemoryStore
from vale.scene.models import CameraPose, SceneSnapshot
from vale.scene.overlay import draw_scene_overlay
from vale.scene.pipeline import ScenePipelineConfig, SceneUnderstandingPipeline
from vale.scene.providers import (
    ApproximateRelativeDepthProvider,
    DisabledObjectDetector,
    MediaPipeObjectDetector,
)
from vale.scene.scheduler import GPUResourceArbiter
from vale.scene.social_presence import (
    AttentionManager,
    InteractionComfortModel,
    NaturalnessSample,
    NaturalnessTelemetry,
    UnifiedAttentionTarget,
    UnifiedAttentionTargetType,
)
from vale.scene.worker import SceneUnderstandingWorker
from vale.scene.world_model import WorldModelV3
from vale.telemetry.metrics import calculate_metrics
from vale.telemetry.recorder import TelemetryRecorder, TelemetrySample
from vale.ui.motion_lab_window import LiveTuning, MotionLabWindow
from vale.understanding.action_provider import (
    DisabledActionRecognitionProvider,
    TemporalRuleActionProvider,
)
from vale.understanding.attention import BehaviorAttentionAdapter
from vale.understanding.models import UnderstandingSnapshot
from vale.understanding.routines import RoutineMiner, RoutineStore
from vale.understanding.semantic_vision import (
    DisabledSemanticVisionProvider,
    SemanticVisionWorker,
)
from vale.understanding.worker import HumanUnderstandingWorker, UnderstandingPipeline
from vale.vision.camera import CameraSource
from vale.vision.camera_selection import read_camera_index
from vale.vision.face_detector import FaceDetection, build_face_detector
from vale.vision.worker import CameraVisionWorker

_LOGGER = logging.getLogger(__name__)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VALE 0.7 Cognitive & Conversation Integration")
    parser.add_argument("--config", type=Path, default=Path("config/default.yaml"))
    parser.add_argument("--camera", type=int)
    parser.add_argument("--video", type=str)
    actuator = parser.add_mutually_exclusive_group()
    actuator.add_argument("--simulation", action="store_true")
    actuator.add_argument("--hardware", action="store_true")
    parser.add_argument("--port", help="ESP32 serial port, e.g. COM5")
    parser.add_argument(
        "--enable-motion",
        action="store_true",
        help="Explicitly enable motion after a successful hardware preflight",
    )
    parser.add_argument("--preflight", action="store_true", help="Check ESP32 and exit safely")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--no-conversation", action="store_true")
    return parser


def _motion_from_tuning(base: MotionConfig, tuning: LiveTuning) -> MotionConfig:
    return replace(
        base,
        pan=replace(base.pan, proportional_gain=tuning.gain_pan),
        tilt=replace(base.tilt, proportional_gain=tuning.gain_tilt),
        dead_zone_x=tuning.deadzone_x,
        dead_zone_y=tuning.deadzone_y,
        smoothing_alpha=tuning.smoothing,
        maximum_speed_deg_per_second=tuning.max_velocity,
        maximum_acceleration_deg_per_second2=tuning.max_acceleration,
        neutral_return_delay_seconds=tuning.neutral_delay,
    )


def _save_profile(path: Path, tuning: LiveTuning) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "motion": {
            "dead_zone_x": tuning.deadzone_x,
            "dead_zone_y": tuning.deadzone_y,
            "smoothing_alpha": tuning.smoothing,
            "maximum_speed_deg_per_second": tuning.max_velocity,
            "maximum_acceleration_deg_per_second2": tuning.max_acceleration,
            "neutral_return_delay_seconds": tuning.neutral_delay,
            "pan": {"proportional_gain": tuning.gain_pan},
            "tilt": {"proportional_gain": tuning.gain_tilt},
        }
    }
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)


def _camera_panel(
    frame: np.ndarray | None,
    detection: FaceDetection | None,
    motion: MotionConfig,
    state: str,
    show_face: bool = True,
) -> np.ndarray:
    if frame is None:
        panel = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(panel, "CAMERA OFF / UNAVAILABLE", (80, 240), 0, 0.8, (100, 100, 230), 2)
        return panel
    panel = frame.copy()
    height, width = panel.shape[:2]
    cx, cy = width // 2, height // 2
    dx, dy = int(width * motion.dead_zone_x / 2), int(height * motion.dead_zone_y / 2)
    cv2.rectangle(panel, (cx - dx, cy - dy), (cx + dx, cy + dy), (80, 200, 210), 2)
    cv2.drawMarker(panel, (cx, cy), (160, 160, 160), cv2.MARKER_CROSS, 18, 1)
    if detection is not None and show_face:
        tx = detection.x + detection.width // 2
        ty = detection.y + detection.height // 2
        cv2.rectangle(
            panel,
            (detection.x, detection.y),
            (detection.x + detection.width, detection.y + detection.height),
            (80, 230, 120),
            2,
        )
        cv2.drawMarker(panel, (tx, ty), (80, 230, 120), cv2.MARKER_CROSS, 16, 2)
        cv2.arrowedLine(panel, (cx, cy), (tx, ty), (80, 180, 250), 2, tipLength=0.08)
        obs = detection.observation
        cv2.putText(
            panel,
            f"error x={obs.center_x_normalized:+.3f} y={obs.center_y_normalized:+.3f}",
            (16, height - 18),
            0,
            0.55,
            (235, 235, 235),
            2,
        )
    cv2.putText(panel, state, (16, 32), 0, 0.7, (80, 220, 250), 2)
    return panel


class MotionLab:
    """Canonical VALE application from camera through one planner to one actuator."""

    def __init__(
        self,
        config: ValeConfig,
        camera_index: int,
        video: str | None,
        actuator: Actuator | None = None,
        enable_motion: bool = True,
    ) -> None:
        self.config = config
        self.source: int | str = camera_index if video is None else video
        self.detector = build_face_detector(config.vision)
        self.worker = self._new_worker()
        provider = build_human_pose_provider(config.perception)
        self.human_worker = HumanPerceptionWorker(
            provider,
            config.perception.inference_hz,
            config.perception.history_seconds,
            config.perception.lost_timeout_seconds,
            config.perception.target_switch_margin,
        )
        self.attention = AttentionController(
            config.attention.stability_delay_seconds,
            config.attention.head_move_threshold,
            config.attention.head_release_threshold,
            config.motion.lost_target_hold_seconds,
            config.attention.minimum_move_interval_seconds,
        )
        self.tracker = HeadTrackingController(config.motion)
        self.actuator: Actuator = actuator or SimulatorActuator(config.motion)
        self.planner = MotionPlanner(config.motion)
        self._enable_motion_at_start = enable_motion
        self.motion_enabled = False
        self.face = RobotFaceDisplay(config.face)
        self.face_arbiter = FaceIntentArbiter()
        self.gaze = EyeHeadCoordinator(config.attention.eye_head_coordination)
        self.head_gesture = HeadGestureController()
        self.human_attention = BehaviorAttentionAdapter()
        object_model = Path(config.scene.object_model_path)
        object_detector = (
            MediaPipeObjectDetector(
                object_model,
                config.scene.minimum_object_confidence,
            )
            if config.scene.enabled
            and config.scene.object_provider == "mediapipe_tasks"
            and object_model.is_file()
            else DisabledObjectDetector()
        )
        scene_memory = (
            SceneMemoryStore(Path(config.scene.scene_database_path))
            if config.scene.enabled
            else None
        )
        depth_model = Path(config.scene.depth_model_path)
        depth_provider = (
            DepthAnythingV2Provider(depth_model)
            if config.scene.depth_provider == "depth_anything_v2" and depth_model.is_dir()
            else ApproximateRelativeDepthProvider()
        )
        self.depth_ai_active = isinstance(depth_provider, DepthAnythingV2Provider)
        self.scene_pipeline = SceneUnderstandingPipeline(
            object_detector,
            depth_provider,
            ScenePipelineConfig(object_hz=config.scene.object_inference_hz),
            scene_memory,
        )
        self.scene_behavior = SceneBehaviorPolicy()
        self.scene_attention = SceneAttentionAdapter()
        self.social_attention = AttentionManager()
        self.comfort = InteractionComfortModel()
        self.naturalness = NaturalnessTelemetry()
        self.world_model = WorldModelV3()
        expression_model = Path(config.scene.expression_model_path)
        self.expression_provider = (
            MediaPipeBlendshapeProvider(expression_model)
            if config.scene.enabled
            and config.scene.expression_provider == "mediapipe_blendshapes"
            and expression_model.is_file()
            else DisabledFacialExpressionProvider()
        )
        self.scene_worker = SceneUnderstandingWorker(
            self.scene_pipeline,
            self.expression_provider,
        )
        local_mode = LocalAIDebugMode(config.scene.local_ai_debug_mode)
        grounding_path = Path(config.scene.grounding_model_path)
        vlm_path = Path(config.scene.vlm_model_path)
        grounding = (
            GroundingDINOProvider(grounding_path)
            if grounding_path.is_dir()
            and local_mode in {LocalAIDebugMode.SEMANTIC_OBJECT_AI, LocalAIDebugMode.FULL_LOCAL_AI}
            else None
        )
        vlm = (
            SmolVLM2Provider(vlm_path)
            if vlm_path.is_dir()
            and local_mode in {LocalAIDebugMode.VLM, LocalAIDebugMode.FULL_LOCAL_AI}
            else None
        )
        gpu_total = 6140
        try:
            import torch

            if torch.cuda.is_available():
                gpu_total = round(torch.cuda.get_device_properties(0).total_memory / 1024 / 1024)
        except ImportError:
            pass
        self.gpu_arbiter = GPUResourceArbiter(gpu_total, normal_reserve_mb=900)
        self.local_ai = LocalAIController(grounding, vlm, local_mode, self.gpu_arbiter)
        routine_store = RoutineStore(config.understanding.routine_database_path)
        semantic_worker = SemanticVisionWorker(
            DisabledSemanticVisionProvider(),
            config.understanding.semantic_vision_cooldown_seconds,
        )
        action_provider = (
            TemporalRuleActionProvider()
            if config.understanding.action_provider == "temporal_rules"
            else DisabledActionRecognitionProvider()
        )
        understanding_pipeline = UnderstandingPipeline(
            action_provider,
            semantic_worker,
            RoutineMiner(config.understanding.routine_minimum_occurrences, routine_store),
            config.understanding.action_window_seconds,
        )
        self.understanding_worker = HumanUnderstandingWorker(
            understanding_pipeline, config.understanding.inference_hz
        )
        memory_store = ConversationMemoryStore(Path(config.scene.scene_database_path))
        model_path = Path(config.conversation.model_path)
        llm_provider = (
            LlamaCppLanguageModelProvider(
                model_path,
                config.conversation.context_tokens,
                config.conversation.gpu_layers,
                config.conversation.maximum_response_tokens,
                config.conversation.temperature,
            )
            if config.conversation.enabled
            and model_path.is_file()
            and importlib.util.find_spec("llama_cpp") is not None
            else UnavailableLanguageModelProvider(
                "conversation model or llama.cpp runtime missing; run 1_SETUP_VALE.bat"
            )
        )
        stt_path = Path(config.conversation.stt_model_path)
        stt = (
            FasterWhisperSTTProvider(
                stt_path,
                config.conversation.stt_device,
                config.conversation.stt_compute_type,
            )
            if config.conversation.enabled
            and config.conversation.voice_enabled
            and stt_path.exists()
            and importlib.util.find_spec("faster_whisper") is not None
            else None
        )
        tts_path = Path(config.conversation.tts_model_path)
        tts = (
            PiperSpeechSynthesisProvider(tts_path)
            if config.conversation.enabled
            and config.conversation.voice_enabled
            and tts_path.is_file()
            and importlib.util.find_spec("piper") is not None
            else TextOnlySpeechSynthesisProvider()
        )
        microphone = (
            SoundDeviceAudioInputProvider(config.conversation.microphone_sample_rate)
            if stt is not None and importlib.util.find_spec("sounddevice") is not None
            else None
        )
        memory_policy = MemoryPolicy(memory_store, config.conversation.memory_enabled)
        orchestrator = ConversationOrchestrator(
            llm_provider,
            memory_store,
            memory_policy,
            fast_text_mode=config.conversation.fast_text_mode,
        )
        microphone_block_seconds = 0.05
        self.conversation = ConversationRuntime(
            orchestrator,
            NonverbalBehaviorPlanner(),
            tts,
            stt,
            microphone,
            EnergyVoiceActivityDetector(
                config.conversation.vad_threshold_rms,
                end_blocks=max(
                    10,
                    round(config.conversation.vad_silence_seconds / microphone_block_seconds),
                ),
            ),
            self.gpu_arbiter,
            config.conversation.llm_vram_reserve_mb,
            config.conversation.minimum_utterance_seconds,
        )
        self.twin = MotionVisualizer(config.motion, width=540, height=500)
        self.window = MotionLabWindow(config.motion)
        self.recorder = TelemetryRecorder(config.telemetry.directory)
        self.samples: list[TelemetrySample] = []
        self.mode = TrackingMode.VALE
        self.system_state = SystemState.STARTING
        self.emergency = False
        self.privacy = False
        self.camera_privacy = False
        self.microphone_enabled = False
        self.last_seen_at: float | None = None
        self.overlay = OverlaySettings()
        self._last_human_frame_timestamp = float("-inf")
        self._last_understanding_timestamp = float("-inf")
        self._last_scene_frame_timestamp = float("-inf")
        self._camera_times: deque[float] = deque(maxlen=90)
        self._last_local_ai_trigger = ""
        self._last_naturalness_at = float("-inf")
        self._manual_naturalness_rating = 3
        self._camera_worker_running = False

    @property
    def visual_privacy(self) -> bool:
        return self.privacy or self.camera_privacy

    def _new_worker(self) -> CameraVisionWorker:
        camera = CameraSource(
            self.source, self.config.app.frame_width, self.config.app.frame_height
        )
        return CameraVisionWorker(camera, self.detector)

    def run(self) -> None:
        self.actuator.connect()
        if self._enable_motion_at_start:
            health = self.actuator.health()
            if bool(health.get("estop_latched", False)):
                self.actuator.reset_estop()
            self.actuator.enable_motion()
            self.motion_enabled = True
        else:
            self.actuator.disable_motion()
        self.worker.start()
        self._camera_worker_running = True
        self.human_worker.start()
        self.understanding_worker.start()
        self.scene_worker.start()
        self.scene_worker.set_enabled(self.config.scene.enabled)
        self.understanding_worker.set_enabled(self.config.understanding.enabled)
        self.conversation.start(
            load_model=(
                self.config.conversation.enabled
                and Path(self.config.conversation.model_path).is_file()
            )
        )
        previous = time.monotonic()
        last_telemetry = 0.0
        motion = self.planner.update(self.tracker.desired_pose, 0.02)
        try:
            while True:
                now = time.monotonic()
                self.actuator.poll(now)
                dt = max(0.001, min(0.1, now - previous))
                previous = now
                snapshot = self.worker.snapshot()
                visual_privacy = self.visual_privacy
                detection = None if visual_privacy else snapshot.detection
                if (
                    not visual_privacy
                    and snapshot.frame is not None
                    and snapshot.timestamp > self._last_human_frame_timestamp
                ):
                    self.human_worker.submit(snapshot.frame, snapshot.timestamp)
                    self._last_human_frame_timestamp = snapshot.timestamp
                    self._camera_times.append(snapshot.timestamp)
                human_snapshot = self.human_worker.snapshot()
                human_observation = None if visual_privacy else human_snapshot.observation
                human_state = HumanState() if visual_privacy else human_snapshot.state
                if (
                    not visual_privacy
                    and human_snapshot.timestamp > self._last_understanding_timestamp
                ):
                    self.understanding_worker.submit(
                        human_observation,
                        human_state,
                        now,
                        self.emergency,
                        snapshot.frame
                        if self.config.understanding.semantic_vision_enabled
                        else None,
                    )
                    self._last_understanding_timestamp = human_snapshot.timestamp
                understanding_snapshot = (
                    UnderstandingSnapshot()
                    if visual_privacy
                    else self.understanding_worker.snapshot()
                )
                human_target = self.human_attention.select(
                    human_observation,
                    human_state,
                    understanding_snapshot.state.behavior_intent,
                    now,
                )
                camera_pose = CameraPose(
                    pan_deg=motion.actual_pose.pan_deg - self.config.motion.pan.neutral_deg,
                    tilt_deg=motion.actual_pose.tilt_deg - self.config.motion.tilt.neutral_deg,
                )
                if (
                    not visual_privacy
                    and snapshot.frame is not None
                    and snapshot.timestamp > self._last_scene_frame_timestamp
                ):
                    self.scene_worker.submit(
                        snapshot.frame,
                        snapshot.timestamp,
                        human_observation,
                        camera_pose,
                    )
                    self.local_ai.submit_frame(snapshot.frame, snapshot.timestamp)
                    self._last_scene_frame_timestamp = snapshot.timestamp
                scene_snapshot = self.scene_worker.snapshot()
                if scene_snapshot.changes:
                    latest_change = scene_snapshot.changes[-1]
                    if (
                        latest_change.change_id != self._last_local_ai_trigger
                        and snapshot.frame is not None
                    ):
                        changed = next(
                            (
                                item
                                for item in scene_snapshot.objects
                                if item.object_id == latest_change.object_id
                            ),
                            None,
                        )
                        labels = (
                            (changed.label, "object in hand", "new object")
                            if changed
                            else ("new object",)
                        )
                        self.local_ai.trigger_object_query(snapshot.frame, now, labels)
                        self.local_ai.trigger_vlm(now, "visible_action")
                        self._last_local_ai_trigger = latest_change.change_id
                scene_decision = self.scene_behavior.decide(
                    scene_snapshot,
                    now,
                    self.emergency,
                    visual_privacy,
                )
                scene_target = self.scene_attention.select(scene_decision, scene_snapshot)
                human_target = self._select_social_target(
                    human_target,
                    scene_target,
                    scene_snapshot,
                    scene_decision.reason,
                    now,
                    human_observation is not None,
                )
                observation = self._attention_observation(
                    detection, human_target, human_observation, now
                )
                if observation is not None:
                    self.last_seen_at = now
                decision = self.attention.update(observation, now, self.mode)

                tuned = _motion_from_tuning(self.config.motion, self.window.tuning())
                self.tracker.config = tuned
                self.planner.config = tuned
                desired, error_x, error_y = self.tracker.update(
                    decision.observation,
                    decision.should_move_head,
                    self.mode,
                )
                returning = False
                if observation is None and self.last_seen_at is not None:
                    absence = now - self.last_seen_at
                    if absence >= tuned.neutral_return_delay_seconds:
                        desired = self.tracker.neutral()
                        returning = True

                gesture = self.conversation.consume_head_gesture()
                if gesture is not HeadGestureIntent.NONE:
                    self.head_gesture.start(gesture, desired, now)
                gesture_pose = self.head_gesture.pose(
                    now,
                    attention_interrupt=bool(
                        human_target is not None
                        and human_target.type is AttentionTargetType.POINTING_TARGET
                    ),
                    estop=self.emergency or self.privacy,
                )
                if gesture_pose is not None:
                    desired = gesture_pose

                self.system_state = self._state(
                    snapshot.camera_active, observation, decision.state, returning
                )
                health = self.actuator.health()
                can_move = (
                    self.motion_enabled
                    and not self.emergency
                    and not self.privacy
                    and bool(health.get("connected", False))
                    and bool(health.get("motion_enabled", False))
                    and not bool(health.get("estop_latched", False))
                )
                motion, _command = plan_and_dispatch(
                    self.planner,
                    self.actuator,
                    desired,
                    now,
                    dt,
                    can_move,
                    returning,
                )
                world_state = self.world_model.update_unified(
                    now,
                    understanding_snapshot.state,
                    scene_snapshot,
                    scene_decision,
                    human_target,
                    self.social_attention.target,
                    self.system_state.value,
                    motion,
                    self.actuator.health(),
                    understanding_snapshot.events,
                    visual_privacy,
                )
                context_packet = build_unified_context_packet(world_state)
                if self.camera_privacy and not self.privacy:
                    context_packet = replace(context_packet, privacy_active=False)
                self.conversation.update_world(context_packet)
                self.scene_pipeline.config = replace(
                    self.scene_pipeline.config,
                    object_hz=self.gpu_arbiter.recommended_depth_hz(
                        self.config.scene.object_inference_hz
                    ),
                )
                gaze_x = error_x if human_target is None else human_target.gaze_x
                gaze_y = error_y if human_target is None else human_target.gaze_y
                gaze = self.gaze.update(gaze_x, gaze_y, motion.moving)
                self.face.update(
                    gaze.x, gaze.y, observation is not None or human_observation is not None
                )
                self.face_arbiter.submit(self.conversation.current_face_intent(now))
                self.face.apply_intent(self.face_arbiter.current(now), now)
                face_frame = self.face.draw(now)
                twin_frame = self.twin.draw(motion.actual_pose, motion.desired_pose, face_frame)
                mini = draw_mini_skeleton(human_observation, human_state, 200, 175)
                twin_frame[10:185, 330:530] = mini
                panel = _camera_panel(
                    None if visual_privacy else snapshot.frame,
                    detection,
                    tuned,
                    decision.state,
                    self.overlay.face,
                )
                attention_xy = None
                if human_target is not None:
                    attention_xy = (human_target.gaze_x, human_target.gaze_y)
                panel = draw_human_overlay(
                    panel,
                    human_observation,
                    human_state,
                    human_snapshot.events,
                    self.overlay,
                    attention_xy,
                )
                panel = draw_scene_overlay(panel, scene_snapshot, self.overlay)
                target_xy = (
                    None
                    if observation is None
                    else (
                        observation.center_x_normalized,
                        observation.center_y_normalized,
                    )
                )
                if (
                    self.recorder.recording
                    and now - last_telemetry >= 1.0 / self.config.telemetry.rate_hz
                ):
                    sample = self._sample(
                        now,
                        observation,
                        decision.state,
                        motion,
                        tuned,
                        human_observation,
                        human_state,
                        human_target,
                        understanding_snapshot,
                        scene_snapshot,
                    )
                    self.recorder.append(sample)
                    self.samples.append(sample)
                    last_telemetry = now
                if now - self._last_naturalness_at >= 0.5:
                    selected = self.social_attention.target
                    self.naturalness.record(
                        NaturalnessSample(
                            now,
                            0.0 if selected is None else selected.confidence,
                            UnifiedAttentionTargetType.NEUTRAL
                            if selected is None
                            else selected.type,
                            0,
                            self.local_ai.status().queue_length,
                        )
                    )
                    self._last_naturalness_at = now
                local_ai_status = replace(
                    self.local_ai.status(),
                    depth_status="AI" if self.depth_ai_active else "FALLBACK",
                    vram_budget_mb=self.config.scene.vram_budget_mb,
                )
                canvas = self.window.draw(
                    panel,
                    twin_frame,
                    motion,
                    self.mode,
                    self.system_state.value,
                    decision.state,
                    target_xy,
                    self.recorder.recording,
                    snapshot.camera_active and not visual_privacy,
                    self.emergency,
                    human_state.activity.value,
                    human_state.gesture.value,
                    AttentionTargetType.NONE.value
                    if human_target is None
                    else human_target.type.value,
                    replace(human_snapshot.metrics, camera_fps=self._camera_fps()),
                    (
                        f"POSE {human_snapshot.provider_name}"
                        if human_snapshot.provider_available
                        else "POSE FALLBACK V0"
                    ),
                    understanding_snapshot.state,
                    understanding_snapshot.events,
                    understanding_snapshot.metrics,
                    scene_snapshot,
                    local_ai_status,
                    motion_enabled=self.motion_enabled,
                    actuator_health=self.actuator.health(),
                    attention_reason=(
                        ""
                        if self.social_attention.target is None
                        else self.social_attention.target.reason
                    ),
                    conversation=self.conversation.snapshot(),
                    nonverbal=self.conversation.current_plan,
                )
                key = self.window.show(canvas)
                if self.window.emergency_clicked:
                    self.window.emergency_clicked = False
                    key = ord("e")
                if self.window.stop_speaking_clicked:
                    self.window.stop_speaking_clicked = False
                    self.conversation.stop_speaking()
                if self.window.microphone_clicked:
                    self.window.microphone_clicked = False
                    self._toggle_microphone()
                consumed = self.window.consume_conversation_key(key)
                submitted = self.window.take_submitted_text()
                if submitted:
                    self.conversation.submit_text(submitted)
                if not consumed and key == 27:
                    self.conversation.stop_speaking()
                    consumed = True
                if not consumed and key == ord("q"):
                    break
                if not consumed:
                    self._handle_key(key)
                remaining = 1.0 / 50.0 - (time.monotonic() - now)
                if remaining > 0:
                    time.sleep(remaining)
        finally:
            self.recorder.stop()
            self.conversation.close()
            self.actuator.close()
            self.human_worker.close()
            self.understanding_worker.close()
            self.scene_worker.close()
            self.local_ai.close()
            self.worker.close()
            self.window.close()

    def _state(
        self,
        camera_active: bool,
        observation: FaceObservation | None,
        attention_state: str,
        returning: bool,
    ) -> SystemState:
        if self.emergency:
            return SystemState.EMERGENCY_STOP
        if self.privacy:
            return SystemState.PRIVACY
        if not camera_active:
            return SystemState.CAMERA_ERROR
        if returning:
            return SystemState.RETURNING_TO_NEUTRAL
        if observation is None:
            return SystemState.TARGET_LOST if self.last_seen_at is not None else SystemState.IDLE
        if attention_state == "ACQUIRING":
            return SystemState.TARGET_DETECTED
        return SystemState.TRACKING

    def _select_social_target(
        self,
        human_target: HumanAttentionTarget | None,
        scene_target: HumanAttentionTarget | None,
        scene: SceneSnapshot,
        scene_reason: str,
        now: float,
        user_present: bool,
    ) -> HumanAttentionTarget | None:
        salient = bool(scene.changes or scene.interactions or scene.pointing or scene.expressions)
        comfort = self.comfort.update(now, user_present, salient, scene_reason)
        candidates: list[UnifiedAttentionTarget] = []
        if human_target is not None:
            target_type = (
                UnifiedAttentionTargetType.USER_FACE
                if human_target.type in {AttentionTargetType.FACE, AttentionTargetType.HEAD}
                else UnifiedAttentionTargetType.USER_HAND_LEFT
                if human_target.type is AttentionTargetType.LEFT_HAND
                else UnifiedAttentionTargetType.USER_HAND_RIGHT
                if human_target.type is AttentionTargetType.RIGHT_HAND
                else UnifiedAttentionTargetType.USER_BODY
            )
            candidates.append(
                UnifiedAttentionTarget(
                    target_type,
                    "user",
                    human_target.gaze_x,
                    human_target.gaze_y,
                    human_target.confidence * comfort.direct_gaze_weight,
                    now + 0.3,
                    "human perception proposal",
                )
            )
        if scene_target is not None:
            target_type = (
                UnifiedAttentionTargetType.POINTED_OBJECT
                if scene_target.type is AttentionTargetType.POINTING_TARGET
                else UnifiedAttentionTargetType.HELD_OBJECT
                if scene.interactions
                else UnifiedAttentionTargetType.NEW_OBJECT
                if scene.changes
                else UnifiedAttentionTargetType.SCENE_REGION
            )
            candidates.append(
                UnifiedAttentionTarget(
                    target_type,
                    scene_reason,
                    scene_target.gaze_x,
                    scene_target.gaze_y,
                    scene_target.confidence,
                    now + 0.9,
                    scene_reason,
                )
            )
        if comfort.should_look_away:
            direction = -0.34 if int(now) % 2 else 0.34
            candidates.append(
                UnifiedAttentionTarget(
                    UnifiedAttentionTargetType.LOOK_AWAY,
                    None,
                    direction,
                    0.08,
                    0.75,
                    now + 0.7,
                    "brief comfort gaze break",
                )
            )
        selected = self.social_attention.select(tuple(candidates), now)
        if selected.type is UnifiedAttentionTargetType.NEUTRAL:
            return None
        mapped_type = {
            UnifiedAttentionTargetType.USER_FACE: AttentionTargetType.FACE,
            UnifiedAttentionTargetType.USER_BODY: AttentionTargetType.BODY_CENTER,
            UnifiedAttentionTargetType.USER_HANDS: AttentionTargetType.LEFT_HAND,
            UnifiedAttentionTargetType.USER_HAND_LEFT: AttentionTargetType.LEFT_HAND,
            UnifiedAttentionTargetType.USER_HAND_RIGHT: AttentionTargetType.RIGHT_HAND,
            UnifiedAttentionTargetType.POINTED_OBJECT: AttentionTargetType.POINTING_TARGET,
            UnifiedAttentionTargetType.HELD_OBJECT: AttentionTargetType.OBJECT,
            UnifiedAttentionTargetType.NEW_OBJECT: AttentionTargetType.OBJECT,
            UnifiedAttentionTargetType.SCENE_REGION: AttentionTargetType.ZONE,
            UnifiedAttentionTargetType.LOOK_AWAY: AttentionTargetType.ZONE,
        }[selected.type]
        return HumanAttentionTarget(
            mapped_type,
            selected.normalized_x,
            selected.normalized_y,
            selected.normalized_x * 0.45,
            selected.normalized_y * 0.45,
            selected.confidence,
        )

    @staticmethod
    def _observation(detection: FaceDetection | None, now: float) -> FaceObservation | None:
        if detection is None:
            return None
        obs = detection.observation
        size = min(1.0, (detection.width * detection.height) / (640.0 * 480.0))
        return replace(obs, face_size_normalized=size, timestamp=now)

    def _attention_observation(
        self,
        detection: FaceDetection | None,
        human_target: HumanAttentionTarget | None,
        human: HumanObservation | None,
        now: float,
    ) -> FaceObservation | None:
        face = self._observation(detection, now)
        if face is not None:
            return face
        if human_target is None:
            return None
        return FaceObservation(
            human_target.head_x,
            human_target.head_y,
            human_target.confidence,
            0.0 if human is None else human.apparent_scale,
            now,
        )

    def _sample(
        self,
        now: float,
        observation: FaceObservation | None,
        attention_state: str,
        motion: MotionState,
        tuned: MotionConfig,
        human: HumanObservation | None,
        human_state: HumanState,
        human_target: HumanAttentionTarget | None,
        understanding: UnderstandingSnapshot,
        scene: SceneSnapshot,
    ) -> TelemetrySample:
        x = None if observation is None else observation.center_x_normalized
        y = None if observation is None else observation.center_y_normalized
        conversation = self.conversation.snapshot()
        return TelemetrySample(
            now,
            x,
            y,
            0.0 if observation is None else observation.face_size_normalized,
            self.system_state.value,
            attention_state,
            motion.desired_pose.pan_deg,
            motion.desired_pose.tilt_deg,
            motion.actual_pose.pan_deg,
            motion.actual_pose.tilt_deg,
            motion.velocity.pan_deg_s,
            motion.velocity.tilt_deg_s,
            motion.acceleration.pan_deg_s2,
            motion.acceleration.tilt_deg_s2,
            x is not None
            and y is not None
            and abs(x) <= tuned.dead_zone_x
            and abs(y) <= tuned.dead_zone_y,
            human is not None,
            "" if human is None else human.person_id,
            human_state.activity.value,
            human_state.gesture.value,
            None if human is None else human.body_center_x,
            None if human is None else human.body_center_y,
            0.0 if human is None else human.apparent_scale,
            human_state.body_velocity_x,
            human_state.body_velocity_y,
            human_state.motion_salience,
            AttentionTargetType.NONE.value if human_target is None else human_target.type.value,
            None if human_target is None else human_target.gaze_x,
            None if human_target is None else human_target.gaze_y,
            0.0 if human is None else human.confidence,
            understanding.state.primary_action.type.value,
            understanding.state.action_confidence,
            understanding.state.semantic.action,
            understanding.state.semantic.confidence,
            understanding.state.novelty,
            understanding.state.social_salience,
            understanding.state.behavior_intent.value,
            understanding.state.current_episode_id,
            understanding.state.routine_candidate,
            understanding.metrics.action_latency_ms,
            understanding.metrics.semantic_latency_ms,
            understanding.metrics.pipeline_latency_ms,
            len(scene.objects),
            len(scene.graph.edges),
            "" if not scene.interactions else scene.interactions[0].type.value,
            ""
            if not scene.pointing or scene.pointing[0].target_object_id is None
            else scene.pointing[0].target_object_id,
            "" if not scene.expressions else scene.expressions[0].cue.value,
            "" if not scene.changes else scene.changes[-1].type.value,
            conversation_state=conversation.state.value,
            conversation_latency_ms=conversation.llm_metrics.total_latency_ms,
            stt_latency_ms=conversation.stt_latency_ms,
            tts_latency_ms=conversation.tts_latency_ms,
            conversation_reaction=conversation.reaction_selected,
            memory_retrieved_count=conversation.memory_retrieved_count,
            memory_written_count=conversation.memory_written_count,
        )

    def _handle_key(self, key: int) -> None:
        if key == ord("v"):
            self.mode = TrackingMode.RAW if self.mode is TrackingMode.VALE else TrackingMode.VALE
        elif key == ord("r"):
            if self.recorder.recording:
                path = self.recorder.stop()
                metrics = calculate_metrics(self.samples)
                _LOGGER.info("Recorded %s; metrics=%s", path, metrics)
            else:
                self.samples.clear()
                _LOGGER.info("Recording %s", self.recorder.start())
        elif key == ord("s"):
            _save_profile(Path("config/profiles/desk.yaml"), self.window.tuning())
            _LOGGER.info("Saved config/profiles/desk.yaml")
        elif key == ord("d"):
            self.window.reset_defaults()
        elif key == ord("e"):
            self.emergency = True
            self.motion_enabled = False
            self.head_gesture.cancel()
            self.conversation.stop_speaking()
            self.planner.emergency_stop()
            self.actuator.stop()
        elif key == ord("x"):
            if self.emergency:
                with contextlib.suppress(RuntimeError):
                    self.actuator.reset_estop()
                    self.emergency = False
                    self.motion_enabled = False
        elif key == ord("m"):
            if not self.emergency and not self.privacy:
                with contextlib.suppress(RuntimeError):
                    self.actuator.enable_motion()
                    self.planner.reset_stop()
                    self.motion_enabled = True
        elif key == ord("p"):
            self._set_full_privacy(not self.privacy)
        elif key == ord("o"):
            self._set_camera_privacy(not self.camera_privacy)
        elif key == ord("l"):
            self._toggle_microphone()
        elif key == ord("k"):
            policy = self.conversation.orchestrator.memory_policy
            policy.set_enabled(not policy.enabled)
        elif key == ord("1"):
            self.overlay.face = not self.overlay.face
        elif key == ord("2"):
            self.overlay.pose = not self.overlay.pose
        elif key == ord("3"):
            self.overlay.hands = not self.overlay.hands
        elif key == ord("4"):
            self.overlay.objects = not self.overlay.objects
        elif key == ord("5"):
            self.overlay.depth = not self.overlay.depth
        elif key == ord("6"):
            self.overlay.segmentation = not self.overlay.segmentation
        elif key == ord("7"):
            self.overlay.relations = not self.overlay.relations
        elif key == ord("8"):
            self.overlay.pointing = not self.overlay.pointing
        elif key == ord("9"):
            self.overlay.expressions = not self.overlay.expressions
        elif key == ord("n"):
            self._manual_naturalness_rating = self._manual_naturalness_rating % 5 + 1
            with contextlib.suppress(RuntimeError):
                self.naturalness.rate_latest(self._manual_naturalness_rating)

    def _set_full_privacy(self, active: bool) -> None:
        before = self.visual_privacy
        self.privacy = active
        if active:
            self.motion_enabled = False
            self.head_gesture.cancel()
            self.planner.emergency_stop()
            self.actuator.disable_motion()
        self.conversation.set_privacy(active)
        if before != self.visual_privacy:
            self._set_visual_enabled(not self.visual_privacy)

    def _set_camera_privacy(self, active: bool) -> None:
        before = self.visual_privacy
        self.camera_privacy = active
        if before != self.visual_privacy:
            self._set_visual_enabled(not self.visual_privacy)

    def _set_visual_enabled(self, enabled: bool) -> None:
        if enabled:
            if not self._camera_worker_running:
                self.worker = self._new_worker()
                self.worker.start()
                self._camera_worker_running = True
            self.human_worker.set_enabled(self.config.perception.enabled)
            self.understanding_worker.set_enabled(self.config.understanding.enabled)
            self.scene_worker.set_enabled(self.config.scene.enabled)
            return
        self.human_worker.set_enabled(False)
        self.understanding_worker.set_enabled(False)
        self.scene_worker.set_enabled(False)
        self.scene_behavior.clear()
        self.local_ai.clear()
        self.social_attention.clear()
        self.comfort.clear()
        self.human_attention.clear()
        if self._camera_worker_running:
            self.worker.close()
            self._camera_worker_running = False

    def _toggle_microphone(self) -> None:
        if self.microphone_enabled:
            self.conversation.stop_listening()
            self.microphone_enabled = False
            return
        health = self.conversation.start_listening()
        self.microphone_enabled = health.ready

    def _camera_fps(self) -> float:
        if len(self._camera_times) < 2:
            return 0.0
        duration = self._camera_times[-1] - self._camera_times[0]
        return 0.0 if duration <= 0.0 else (len(self._camera_times) - 1) / duration


def main() -> None:
    args = _parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config(args.config)
    if args.no_conversation:
        config = replace(
            config,
            conversation=replace(config.conversation, enabled=False, voice_enabled=False),
        )
    use_hardware = args.hardware or (
        not args.simulation and config.app.actuator_mode == "serial_esp32"
    )
    if args.port:
        config = replace(config, serial=replace(config.serial, port=args.port))
    selected_actuator: Actuator = (
        SerialESP32Actuator(config.serial, config.motion)
        if use_hardware
        else SimulatorActuator(config.motion)
    )
    if args.preflight:
        if not use_hardware:
            raise SystemExit("--preflight requires --hardware")
        try:
            selected_actuator.connect()
            health = selected_actuator.health()
            print("VALE HARDWARE PRE-FLIGHT")
            for key, value in health.items():
                print(f"{key}: {value}")
            if not bool(health.get("connected")) or not bool(health.get("compatible")):
                raise SystemExit("ESP32 NOT READY")
            print("MOTION: DISABLED")
            print("PRE-FLIGHT PASSED")
        except RuntimeError as exc:
            raise SystemExit(f"ESP32 NOT CONNECTED: {exc}") from exc
        finally:
            selected_actuator.close()
        return
    saved = read_camera_index()
    camera_index = args.camera if args.camera is not None else saved
    if camera_index is None:
        camera_index = config.app.camera_index
    if use_hardware and not args.enable_motion:
        raise SystemExit(
            "Hardware preflight completed but motion is disabled. "
            "Use 3_START_VALE_HARDWARE.bat for explicit ENABLE MOTION."
        )
    application = MotionLab(
        config,
        camera_index,
        args.video,
        selected_actuator,
        enable_motion=(not use_hardware or args.enable_motion),
    )
    try:
        application.run()
    except RuntimeError as exc:
        selected_actuator.close()
        if use_hardware:
            raise SystemExit(f"ESP32 NOT CONNECTED OR MOTION NOT SAFE: {exc}") from exc
        raise


if __name__ == "__main__":
    main()
