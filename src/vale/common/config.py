from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def _merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(dict(merged[key]), value)
        else:
            merged[key] = value
    return merged


@dataclass(frozen=True, slots=True)
class AxisConfig:
    minimum_deg: float
    maximum_deg: float
    neutral_deg: float
    invert: bool
    proportional_gain: float

    def validate(self, name: str) -> None:
        if self.minimum_deg >= self.maximum_deg:
            raise ValueError(f"{name}: minimum_deg must be lower than maximum_deg")
        if not self.minimum_deg <= self.neutral_deg <= self.maximum_deg:
            raise ValueError(f"{name}: neutral_deg must be inside configured limits")
        if self.proportional_gain <= 0:
            raise ValueError(f"{name}: proportional_gain must be positive")


@dataclass(frozen=True, slots=True)
class MotionConfig:
    pan: AxisConfig
    tilt: AxisConfig
    dead_zone_x: float
    dead_zone_y: float
    smoothing_alpha: float
    maximum_speed_deg_per_second: float
    maximum_acceleration_deg_per_second2: float
    lost_target_hold_seconds: float
    neutral_return_delay_seconds: float
    neutral_return_speed_deg_per_second: float
    minimum_meaningful_movement_deg: float = 0.25

    def validate(self) -> None:
        self.pan.validate("pan")
        self.tilt.validate("tilt")
        for name, value in (
            ("dead_zone_x", self.dead_zone_x),
            ("dead_zone_y", self.dead_zone_y),
        ):
            if not 0 <= value < 1:
                raise ValueError(f"{name} must be in [0, 1)")
        if not 0 < self.smoothing_alpha <= 1:
            raise ValueError("smoothing_alpha must be in (0, 1]")
        if self.maximum_speed_deg_per_second <= 0:
            raise ValueError("maximum_speed_deg_per_second must be positive")
        if self.maximum_acceleration_deg_per_second2 <= 0:
            raise ValueError("maximum_acceleration_deg_per_second2 must be positive")
        if self.lost_target_hold_seconds < 0:
            raise ValueError("lost_target_hold_seconds must not be negative")
        if self.neutral_return_delay_seconds < 0:
            raise ValueError("neutral_return_delay_seconds must not be negative")
        if self.neutral_return_speed_deg_per_second <= 0:
            raise ValueError("neutral_return_speed_deg_per_second must be positive")
        if self.minimum_meaningful_movement_deg < 0:
            raise ValueError("minimum_meaningful_movement_deg must not be negative")


@dataclass(frozen=True, slots=True)
class AttentionConfig:
    stability_delay_seconds: float = 0.22
    head_move_threshold: float = 0.18
    head_release_threshold: float = 0.10
    minimum_move_interval_seconds: float = 0.35
    eye_head_coordination: bool = True


@dataclass(frozen=True, slots=True)
class TelemetryConfig:
    directory: str = "data/sessions"
    rate_hz: int = 20


@dataclass(frozen=True, slots=True)
class PerceptionConfig:
    enabled: bool = True
    provider: str = "mediapipe_tasks"
    pose_model_path: str = "models/human/pose_landmarker_lite.task"
    hand_model_path: str = "models/human/hand_landmarker.task"
    inference_hz: int = 12
    maximum_people: int = 2
    minimum_confidence: float = 0.5
    history_seconds: float = 2.5
    lost_timeout_seconds: float = 1.0
    target_switch_margin: float = 0.18
    privacy_clear_seconds: float = 0.25

    def validate(self) -> None:
        if self.provider not in {"mediapipe_tasks", "disabled"}:
            raise ValueError(f"Unsupported perception.provider: {self.provider}")
        if self.inference_hz <= 0:
            raise ValueError("perception.inference_hz must be positive")
        if self.maximum_people <= 0:
            raise ValueError("perception.maximum_people must be positive")
        if not 0.0 <= self.minimum_confidence <= 1.0:
            raise ValueError("perception.minimum_confidence must be in [0, 1]")
        if self.history_seconds <= 0.0:
            raise ValueError("perception.history_seconds must be positive")
        if self.lost_timeout_seconds < 0.0:
            raise ValueError("perception.lost_timeout_seconds must not be negative")
        if self.target_switch_margin < 0.0:
            raise ValueError("perception.target_switch_margin must not be negative")
        if self.privacy_clear_seconds < 0.0:
            raise ValueError("perception.privacy_clear_seconds must not be negative")


@dataclass(frozen=True, slots=True)
class UnderstandingConfig:
    enabled: bool = True
    action_provider: str = "temporal_rules"
    inference_hz: int = 10
    action_window_seconds: float = 3.0
    event_cooldown_seconds: float = 1.0
    reaction_cooldown_seconds: float = 1.5
    immediate_window_seconds: float = 8.0
    recent_window_seconds: float = 300.0
    maximum_session_events: int = 512
    routine_minimum_occurrences: int = 3
    routine_database_path: str = "data/understanding/routines.sqlite"
    semantic_vision_enabled: bool = False
    semantic_vision_provider: str = "disabled"
    semantic_vision_cooldown_seconds: float = 5.0
    dataset_mode_enabled: bool = False

    def validate(self) -> None:
        if self.action_provider not in {"temporal_rules", "disabled"}:
            raise ValueError(f"Unsupported understanding.action_provider: {self.action_provider}")
        if self.semantic_vision_provider not in {"disabled", "local_callable"}:
            raise ValueError(
                "Unsupported understanding.semantic_vision_provider: "
                f"{self.semantic_vision_provider}"
            )
        if self.inference_hz <= 0 or not 1.0 <= self.action_window_seconds <= 5.0:
            raise ValueError("understanding rate/window is outside the supported range")
        if self.routine_minimum_occurrences < 2:
            raise ValueError("understanding.routine_minimum_occurrences must be at least 2")


@dataclass(frozen=True, slots=True)
class SceneConfig:
    enabled: bool = True
    object_provider: str = "mediapipe_tasks"
    object_model_path: str = "models/scene/efficientdet_lite0.tflite"
    object_inference_hz: float = 5.0
    minimum_object_confidence: float = 0.35
    depth_provider: str = "approximate_relative"
    depth_model_path: str = "models/local_ai/depth-anything-v2-small"
    grounding_model_path: str = "models/local_ai/grounding-dino-tiny"
    vlm_model_path: str = "models/local_ai/smolvlm2-500m"
    local_ai_debug_mode: str = "CORE ONLY"
    segmentation_provider: str = "disabled"
    scene_database_path: str = "data/scene/world.sqlite"
    expression_provider: str = "mediapipe_blendshapes"
    expression_model_path: str = "models/scene/face_landmarker.task"
    semantic_memory_provider: str = "disabled"
    vram_budget_mb: int = 3200
    ram_budget_mb: int = 6000

    def validate(self) -> None:
        if self.object_provider not in {"mediapipe_tasks", "disabled"}:
            raise ValueError(f"Unsupported scene.object_provider: {self.object_provider}")
        if self.depth_provider not in {"approximate_relative", "disabled", "depth_anything_v2"}:
            raise ValueError(f"Unsupported scene.depth_provider: {self.depth_provider}")
        if self.segmentation_provider not in {"disabled", "sam2"}:
            raise ValueError(
                f"Unsupported scene.segmentation_provider: {self.segmentation_provider}"
            )
        if self.expression_provider not in {"disabled", "mediapipe_blendshapes"}:
            raise ValueError(f"Unsupported scene.expression_provider: {self.expression_provider}")
        if self.semantic_memory_provider not in {"disabled", "local", "qdrant_local"}:
            raise ValueError(
                f"Unsupported scene.semantic_memory_provider: {self.semantic_memory_provider}"
            )
        if self.object_inference_hz <= 0.0:
            raise ValueError("scene.object_inference_hz must be positive")
        if not 0.0 <= self.minimum_object_confidence <= 1.0:
            raise ValueError("scene.minimum_object_confidence must be in [0, 1]")
        if self.vram_budget_mb <= 0 or self.ram_budget_mb <= 0:
            raise ValueError("scene model budgets must be positive")
        if self.local_ai_debug_mode not in {
            "CORE ONLY",
            "DEPTH AI",
            "SEMANTIC OBJECT AI",
            "VLM",
            "FULL LOCAL AI",
            "SOCIAL PRESENCE DEBUG",
        }:
            raise ValueError("scene.local_ai_debug_mode is unsupported")


@dataclass(frozen=True, slots=True)
class AppConfig:
    simulation: bool
    camera_index: int
    video_path: str | None
    frame_width: int
    frame_height: int
    target_fps: int
    show_camera_preview: bool
    show_robot_face: bool
    show_motion_simulation: bool
    actuator_mode: str = "simulator"


@dataclass(frozen=True, slots=True)
class SerialConfig:
    port: str
    baudrate: int
    command_rate_hz: int
    timeout_seconds: float
    connect_timeout_seconds: float = 3.0
    reconnect_interval_seconds: float = 2.0
    heartbeat_interval_seconds: float = 0.25
    protocol_version: int = 2

    def validate(self) -> None:
        if not self.port:
            raise ValueError("serial.port cannot be empty")
        if self.baudrate <= 0 or self.command_rate_hz <= 0:
            raise ValueError("serial baudrate and command_rate_hz must be positive")
        if self.timeout_seconds <= 0 or self.connect_timeout_seconds <= 0:
            raise ValueError("serial timeouts must be positive")
        if self.reconnect_interval_seconds <= 0 or self.heartbeat_interval_seconds <= 0:
            raise ValueError("serial reconnect and heartbeat intervals must be positive")
        if self.protocol_version < 1:
            raise ValueError("serial.protocol_version must be positive")


@dataclass(frozen=True, slots=True)
class VisionConfig:
    detector: str
    minimum_face_size_px: int
    detection_scale_factor: float
    detection_min_neighbors: int
    profile_detection_min_neighbors: int
    rotated_detection_min_neighbors: int
    enable_profile_detection: bool
    enable_rotated_detection: bool
    equalize_histogram: bool
    rotation_angles_deg: tuple[float, ...]

    def validate(self) -> None:
        if self.detector not in {"haar", "multiview_haar", "multiview-haar"}:
            raise ValueError(f"Unsupported vision.detector: {self.detector}")
        if self.minimum_face_size_px <= 0:
            raise ValueError("minimum_face_size_px must be positive")
        if self.detection_scale_factor <= 1.0:
            raise ValueError("detection_scale_factor must be greater than 1")
        for name, value in (
            ("detection_min_neighbors", self.detection_min_neighbors),
            ("profile_detection_min_neighbors", self.profile_detection_min_neighbors),
            ("rotated_detection_min_neighbors", self.rotated_detection_min_neighbors),
        ):
            if value < 1:
                raise ValueError(f"{name} must be at least 1")
        if any(abs(angle) > 45 for angle in self.rotation_angles_deg):
            raise ValueError("rotation_angles_deg must stay within -45..45 degrees")


@dataclass(frozen=True, slots=True)
class FaceConfig:
    window_width: int
    window_height: int
    blink_interval_min_seconds: float
    blink_interval_max_seconds: float
    blink_duration_seconds: float


@dataclass(frozen=True, slots=True)
class ConversationConfig:
    enabled: bool = True
    fast_text_mode: bool = True
    model_path: str = "models/conversation/Qwen3-4B-Q4_K_M.gguf"
    context_tokens: int = 4096
    maximum_response_tokens: int = 128
    temperature: float = 0.2
    gpu_layers: int = -1
    llm_vram_reserve_mb: int = 3000
    memory_enabled: bool = True
    voice_enabled: bool = True
    microphone_sample_rate: int = 16000
    vad_threshold_rms: float = 0.018
    vad_silence_seconds: float = 0.9
    minimum_utterance_seconds: float = 0.35
    stt_model_path: str = "models/conversation/faster-whisper-small"
    stt_device: str = "cpu"
    stt_compute_type: str = "int8"
    tts_model_path: str = "models/conversation/piper/pl/pl_PL/gosia/medium/pl_PL-gosia-medium.onnx"

    def validate(self) -> None:
        if self.context_tokens < 1024:
            raise ValueError("conversation.context_tokens must be at least 1024")
        if self.maximum_response_tokens <= 0:
            raise ValueError("conversation.maximum_response_tokens must be positive")
        if not 0.0 <= self.temperature <= 1.0:
            raise ValueError("conversation.temperature must be in [0, 1]")
        if self.llm_vram_reserve_mb < 0:
            raise ValueError("conversation.llm_vram_reserve_mb must not be negative")
        if self.microphone_sample_rate != 16000:
            raise ValueError("conversation microphone sample rate must be 16000")
        if self.vad_threshold_rms <= 0.0:
            raise ValueError("conversation.vad_threshold_rms must be positive")
        if self.vad_silence_seconds < 0.5:
            raise ValueError("conversation.vad_silence_seconds must be at least 0.5")
        if self.minimum_utterance_seconds <= 0.0:
            raise ValueError("conversation.minimum_utterance_seconds must be positive")
        if self.stt_device not in {"cpu", "cuda", "auto"}:
            raise ValueError("conversation.stt_device is unsupported")


@dataclass(frozen=True, slots=True)
class ValeConfig:
    app: AppConfig
    serial: SerialConfig
    motion: MotionConfig
    vision: VisionConfig
    face: FaceConfig
    attention: AttentionConfig = AttentionConfig()
    telemetry: TelemetryConfig = TelemetryConfig()
    perception: PerceptionConfig = PerceptionConfig()
    understanding: UnderstandingConfig = UnderstandingConfig()
    scene: SceneConfig = SceneConfig()
    conversation: ConversationConfig = ConversationConfig()


def _axis(data: dict[str, Any]) -> AxisConfig:
    return AxisConfig(**data)


def load_config(path: str | Path) -> ValeConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError("Configuration root must be a mapping")
    inherited = raw.pop("extends", None)
    if inherited is not None:
        inherited_path = (config_path.parent / str(inherited)).resolve()
        with inherited_path.open("r", encoding="utf-8") as handle:
            parent = yaml.safe_load(handle)
        if not isinstance(parent, dict):
            raise ValueError("Inherited configuration root must be a mapping")
        raw = _merge(parent, raw)

    motion_raw = dict(raw["motion"])
    motion = MotionConfig(
        pan=_axis(dict(motion_raw.pop("pan"))),
        tilt=_axis(dict(motion_raw.pop("tilt"))),
        **motion_raw,
    )
    motion.validate()
    vision_raw = dict(raw["vision"])
    vision_raw["rotation_angles_deg"] = tuple(
        float(angle) for angle in vision_raw.get("rotation_angles_deg", (-20.0, 20.0))
    )
    vision = VisionConfig(**vision_raw)
    vision.validate()

    perception = PerceptionConfig(**raw.get("perception", {}))
    perception.validate()
    understanding = UnderstandingConfig(**raw.get("understanding", {}))
    understanding.validate()
    scene = SceneConfig(**raw.get("scene", {}))
    scene.validate()
    conversation = ConversationConfig(**raw.get("conversation", {}))
    conversation.validate()
    app = AppConfig(**raw["app"])
    if app.actuator_mode not in {"simulator", "serial_esp32"}:
        raise ValueError("app.actuator_mode must be simulator or serial_esp32")
    serial = SerialConfig(**raw["serial"])
    serial.validate()
    return ValeConfig(
        app=app,
        serial=serial,
        motion=motion,
        vision=vision,
        face=FaceConfig(**raw["face"]),
        attention=AttentionConfig(**raw.get("attention", {})),
        telemetry=TelemetryConfig(**raw.get("telemetry", {})),
        perception=perception,
        understanding=understanding,
        scene=scene,
        conversation=conversation,
    )
