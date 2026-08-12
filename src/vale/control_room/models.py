from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

from vale.embodiment.expression import ExpressionPlan
from vale.embodiment.geometry import ArmGeometry


class SocialIntent(StrEnum):
    OBSERVE = "OBSERVE"
    ATTEND_USER = "ATTEND_USER"
    LISTEN = "LISTEN"
    ANSWER = "ANSWER"
    ASK = "ASK"
    ACKNOWLEDGE = "ACKNOWLEDGE"
    JOKE = "JOKE"
    LOOK_ASIDE = "LOOK_ASIDE"
    WAIT = "WAIT"
    RETURN_TO_IDLE = "RETURN_TO_IDLE"
    NO_RESPONSE = "NO_RESPONSE"
    ERROR_RECOVERY = "ERROR_RECOVERY"


class BodyPose(StrEnum):
    REST = "REST"
    IDLE = "IDLE"
    ATTEND_USER = "ATTEND_USER"
    LISTEN = "LISTEN"
    THINK = "THINK"
    SPEAK = "SPEAK"
    CURIOUS = "CURIOUS"
    AMUSED = "AMUSED"
    UNCERTAIN = "UNCERTAIN"
    LEAN_IN = "LEAN_IN"
    LEAN_BACK = "LEAN_BACK"
    LOOK_ASIDE = "LOOK_ASIDE"
    SLEEP = "SLEEP"
    ERROR = "ERROR"


class FaceState(StrEnum):
    NEUTRAL = "NEUTRAL"
    LISTENING = "LISTENING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    INTERESTED = "INTERESTED"
    UNCERTAIN = "UNCERTAIN"
    AMUSED = "AMUSED"
    REST = "REST"
    ERROR = "ERROR"


class GazeTargetType(StrEnum):
    USER = "USER"
    OBJECT = "OBJECT"
    ASIDE = "ASIDE"
    NEUTRAL = "NEUTRAL"


class MotionStyle(StrEnum):
    STILL = "STILL"
    CALM = "CALM"
    ATTENTIVE = "ATTENTIVE"
    PLAYFUL = "PLAYFUL"
    CAUTIOUS = "CAUTIOUS"


class ProviderLocation(StrEnum):
    LOCAL = "LOCAL"
    CLOUD = "CLOUD"
    DEGRADED = "DEGRADED"
    DISABLED = "DISABLED"


class ComputeMode(StrEnum):
    LOCAL = "LOCAL"
    HYBRID = "HYBRID"
    QUALITY = "QUALITY"


@dataclass(frozen=True, slots=True)
class Observation:
    timestamp: float = 0.0
    source: str = "none"
    person_present: bool = False
    confidence: float = 0.0
    bounding_box: tuple[int, int, int, int] | None = None
    center: tuple[float, float] | None = None
    looking_toward_vale: bool | None = None
    track_id: str | None = None
    last_seen_at: float | None = None
    event: str | None = None


@dataclass(frozen=True, slots=True)
class PersonState:
    present: bool = False
    track_id: str | None = None
    attention: str = "UNKNOWN"
    activity: str = "UNKNOWN"
    last_seen_at: float | None = None


@dataclass(frozen=True, slots=True)
class SocialContext:
    mode: str = "NORMAL"
    user_available: bool = False
    user_busy: bool = False
    conversation_active: bool = False
    interpretation: str = "Brak osoby w polu widzenia"
    confidence: float = 0.0


@dataclass(frozen=True, slots=True)
class SelfState:
    runtime: str = "STARTING"
    privacy: bool = False
    camera_active: bool = False
    microphone_active: bool = False
    degraded_reasons: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RelationshipState:
    person_id: str = "session-user"
    familiarity: float = 0.2
    trust: float = 0.5
    shared_interactions: int = 0
    last_interaction_at: float | None = None


@dataclass(frozen=True, slots=True)
class InternalState:
    curiosity: float = 0.90
    engagement: float = 0.35
    social_energy: float = 0.65
    playfulness: float = 0.45
    seriousness: float = 0.45
    uncertainty: float = 0.10
    motion_activity: float = 0.35
    interruption_threshold: float = 0.62
    verbal_response_threshold: float = 0.55


@dataclass(frozen=True, slots=True)
class MemoryContext:
    retrieved: tuple[str, ...] = ()
    retrieved_count: int = 0
    written_count: int = 0
    storage: str = "LOCAL SQLITE"


@dataclass(frozen=True, slots=True)
class GazeTarget:
    type: GazeTargetType = GazeTargetType.NEUTRAL
    target_id: str | None = None
    x: float = 0.0
    y: float = 0.0


@dataclass(frozen=True, slots=True)
class ArmPose:
    base_deg: float = 0.0
    shoulder_deg: float = 18.0
    elbow_deg: float = 42.0
    wrist_deg: float = 0.0
    screen_orientation_deg: float = 0.0


@dataclass(frozen=True, slots=True)
class SpeechAction:
    text: str = ""
    enabled: bool = False
    interruptible: bool = True


@dataclass(frozen=True, slots=True)
class BehaviorPlan:
    intent: SocialIntent = SocialIntent.OBSERVE
    body_pose: BodyPose = BodyPose.IDLE
    face_state: FaceState = FaceState.NEUTRAL
    gaze: GazeTarget = field(default_factory=GazeTarget)
    motion_style: MotionStyle = MotionStyle.CALM
    speech: SpeechAction = field(default_factory=SpeechAction)
    duration_ms: int = 500
    reason: str = "runtime initialization"


@dataclass(frozen=True, slots=True)
class EmbodimentState:
    body_pose: BodyPose = BodyPose.IDLE
    arm_pose: ArmPose = field(default_factory=ArmPose)
    face_state: FaceState = FaceState.NEUTRAL
    gaze: GazeTarget = field(default_factory=GazeTarget)
    motion_style: MotionStyle = MotionStyle.CALM
    actuator: str = "SIMULATOR"


@dataclass(frozen=True, slots=True)
class DecisionStep:
    timestamp: float
    code: str
    detail: str
    level: str = "INFO"


@dataclass(frozen=True, slots=True)
class DecisionTrace:
    selected_intent: SocialIntent = SocialIntent.OBSERVE
    summary: str = "Uruchamianie systemu"
    steps: tuple[DecisionStep, ...] = ()


@dataclass(frozen=True, slots=True)
class StageLatency:
    vision_latency_ms: float = 0.0
    stt_latency_ms: float = 0.0
    memory_latency_ms: float = 0.0
    behavior_latency_ms: float = 0.0
    llm_first_token_latency_ms: float = 0.0
    llm_total_latency_ms: float = 0.0
    tts_latency_ms: float = 0.0
    end_to_end_latency_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class ProviderState:
    llm: ProviderLocation = ProviderLocation.DEGRADED
    vision: ProviderLocation = ProviderLocation.LOCAL
    stt: ProviderLocation = ProviderLocation.DEGRADED
    tts: ProviderLocation = ProviderLocation.DEGRADED
    memory: ProviderLocation = ProviderLocation.LOCAL
    details: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PerformanceTelemetry:
    runtime_loop_hz: float = 0.0
    cognitive_event_hz: float = 0.0
    camera_fps: float = 0.0
    camera_source_fps: float = 0.0
    snapshot_bytes: int = 0
    ui_fps: float = 0.0
    ui_render_ms: float = 0.0
    ui_renders_per_second: float = 0.0
    frame_time_variance_ms2: float = 0.0
    dropped_frames: int = 0
    pose_error_deg: float = 0.0
    pose_stable: bool = True


@dataclass(frozen=True, slots=True)
class ConversationMessage:
    role: str
    text: str
    timestamp: float


@dataclass(frozen=True, slots=True)
class WorldState:
    timestamp: float = 0.0
    observation: Observation = field(default_factory=Observation)
    person: PersonState = field(default_factory=PersonState)
    social: SocialContext = field(default_factory=SocialContext)
    self_state: SelfState = field(default_factory=SelfState)
    relationship: RelationshipState = field(default_factory=RelationshipState)


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    version: str = "0.9.1"
    sequence: int = 0
    world: WorldState = field(default_factory=WorldState)
    internal: InternalState = field(default_factory=InternalState)
    memory: MemoryContext = field(default_factory=MemoryContext)
    behavior: BehaviorPlan = field(default_factory=BehaviorPlan)
    embodiment: EmbodimentState = field(default_factory=EmbodimentState)
    expression: ExpressionPlan = field(default_factory=ExpressionPlan)
    geometry: ArmGeometry = field(default_factory=ArmGeometry)
    trace: DecisionTrace = field(default_factory=DecisionTrace)
    latency: StageLatency = field(default_factory=StageLatency)
    providers: ProviderState = field(default_factory=ProviderState)
    performance: PerformanceTelemetry = field(default_factory=PerformanceTelemetry)
    conversation: tuple[ConversationMessage, ...] = ()
    streaming_text: str = ""
    compute_mode: ComputeMode = ComputeMode.HYBRID

    def to_dict(self) -> dict[str, Any]:
        value = _json_value(asdict(self))
        if not isinstance(value, dict):
            raise TypeError("RuntimeSnapshot serialization must produce an object")
        return value


def _json_value(value: Any) -> Any:
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    return value
