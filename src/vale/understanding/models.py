from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType


class KnowledgeLevel(StrEnum):
    OBSERVATION = "OBSERVATION"
    ACTION = "ACTION"
    INFERENCE = "INFERENCE"
    LEARNED_PATTERN = "LEARNED_PATTERN"


class EvidenceSource(StrEnum):
    GEOMETRY = "geometry"
    TEMPORAL_MODEL = "temporal_model"
    SEMANTIC_VISION = "semantic_vision"
    DERIVED = "derived"
    PATTERN = "pattern"


class Presence(StrEnum):
    UNKNOWN = "UNKNOWN"
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"


class Posture(StrEnum):
    UNKNOWN = "UNKNOWN"
    SITTING = "SITTING"
    STANDING = "STANDING"
    CROUCHING = "CROUCHING"
    LEANING = "LEANING"


class Locomotion(StrEnum):
    UNKNOWN = "UNKNOWN"
    STATIONARY = "STATIONARY"
    WALKING = "WALKING"
    APPROACHING = "APPROACHING"
    MOVING_AWAY = "MOVING_AWAY"
    ENTERING_SCENE = "ENTERING_SCENE"
    LEAVING_SCENE = "LEAVING_SCENE"


class ActionType(StrEnum):
    UNKNOWN = "UNKNOWN"
    IDLE = "IDLE"
    STANDING_UP = "STANDING_UP"
    SITTING_DOWN = "SITTING_DOWN"
    WALKING = "WALKING"
    REACHING = "REACHING"
    HAND_TO_FACE = "HAND_TO_FACE"
    HAND_TO_MOUTH = "HAND_TO_MOUTH"
    WAVING = "WAVING"
    POINTING = "POINTING"
    BOTH_HANDS_RAISED = "BOTH_HANDS_RAISED"
    STRETCHING = "STRETCHING"
    ARMS_CROSSED = "ARMS_CROSSED"
    DRINKING_MOTION = "DRINKING_MOTION"
    EATING_MOTION = "EATING_MOTION"
    USING_PHONE_MOTION = "USING_PHONE_MOTION"
    TYPING_MOTION = "TYPING_MOTION"
    WORKING_AT_DESK_MOTION = "WORKING_AT_DESK_MOTION"


class SemanticEventType(StrEnum):
    PERSON_ENTERED = "PERSON_ENTERED"
    PERSON_LEFT = "PERSON_LEFT"
    USER_RETURNED = "USER_RETURNED"
    USER_APPROACHED_VALE = "USER_APPROACHED_VALE"
    USER_MOVED_AWAY = "USER_MOVED_AWAY"
    USER_SAT_DOWN = "USER_SAT_DOWN"
    USER_STOOD_UP = "USER_STOOD_UP"
    USER_STARTED_WALKING = "USER_STARTED_WALKING"
    USER_STOPPED_WALKING = "USER_STOPPED_WALKING"
    USER_REACHED = "USER_REACHED"
    USER_WAVED = "USER_WAVED"
    USER_POINTED = "USER_POINTED"
    USER_STRETCHED = "USER_STRETCHED"
    POSSIBLE_DRINKING = "POSSIBLE_DRINKING"
    POSSIBLE_EATING = "POSSIBLE_EATING"
    POSSIBLE_PHONE_USE = "POSSIBLE_PHONE_USE"
    DESK_ACTIVITY = "DESK_ACTIVITY"
    UNKNOWN_MEANINGFUL_ACTION = "UNKNOWN_MEANINGFUL_ACTION"


class BehaviorIntent(StrEnum):
    IGNORE = "IGNORE"
    MAINTAIN_GAZE = "MAINTAIN_GAZE"
    FOLLOW_PERSON = "FOLLOW_PERSON"
    GLANCE_AT_HAND = "GLANCE_AT_HAND"
    LOOK_AT_GESTURE = "LOOK_AT_GESTURE"
    RETURN_TO_FACE = "RETURN_TO_FACE"
    HEAD_TILT_SMALL = "HEAD_TILT_SMALL"
    ACKNOWLEDGE_WAVE = "ACKNOWLEDGE_WAVE"
    CURIOUS_LOOK = "CURIOUS_LOOK"
    REACQUIRE_PERSON = "REACQUIRE_PERSON"
    WATCH_LEAVING_PERSON = "WATCH_LEAVING_PERSON"
    WATCH_RETURNING_PERSON = "WATCH_RETURNING_PERSON"
    LOOK_AT_POINTED_OBJECT = "LOOK_AT_POINTED_OBJECT"
    GLANCE_AT_NEW_OBJECT = "GLANCE_AT_NEW_OBJECT"
    TRACK_HELD_OBJECT_SHORT = "TRACK_HELD_OBJECT_SHORT"
    ACKNOWLEDGE_OBJECT_INTERACTION = "ACKNOWLEDGE_OBJECT_INTERACTION"
    SOCIAL_SMILE_ACK = "SOCIAL_SMILE_ACK"
    CURIOUS_SCENE_CHANGE = "CURIOUS_SCENE_CHANGE"
    ROOM_SCAN = "ROOM_SCAN"
    RETURN_TO_USER = "RETURN_TO_USER"


@dataclass(frozen=True, slots=True)
class Evidence:
    description: str
    source: EvidenceSource
    confidence: float
    level: KnowledgeLevel = KnowledgeLevel.OBSERVATION


@dataclass(frozen=True, slots=True)
class RecognizedAction:
    type: ActionType = ActionType.UNKNOWN
    confidence: float = 0.0
    started_at: float = 0.0
    evidence: tuple[Evidence, ...] = ()
    provider: str = "fallback"


@dataclass(frozen=True, slots=True)
class SemanticInference:
    action: str = "UNKNOWN"
    confidence: float = 0.0
    evidence: tuple[Evidence, ...] = ()
    candidates: Mapping[str, float] = field(default_factory=dict)
    object_name: str | None = None
    uncertainty: str = "high"

    def __post_init__(self) -> None:
        object.__setattr__(self, "candidates", MappingProxyType(dict(self.candidates)))


@dataclass(frozen=True, slots=True)
class SemanticHumanEvent:
    timestamp: float
    person_id: str
    type: SemanticEventType
    confidence: float
    evidence: tuple[Evidence, ...]
    source: EvidenceSource
    metadata: Mapping[str, str | float | bool] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class Episode:
    episode_id: str
    person_id: str
    started_at: float
    ended_at: float | None
    events: tuple[SemanticHumanEvent, ...]
    dominant_activity: str
    summary: str
    confidence: float
    source: EvidenceSource = EvidenceSource.DERIVED
    open: bool = True


@dataclass(frozen=True, slots=True)
class RoutinePattern:
    pattern_id: str
    signature: tuple[SemanticEventType, ...]
    occurrences: int
    support: float
    typical_duration_seconds: float
    typical_hour: int | None
    confidence: float


@dataclass(frozen=True, slots=True)
class HumanUnderstandingState:
    person_id: str = ""
    timestamp: float = 0.0
    presence: Presence = Presence.UNKNOWN
    visibility: float = 0.0
    pose_confidence: float = 0.0
    posture: Posture = Posture.UNKNOWN
    locomotion: Locomotion = Locomotion.UNKNOWN
    primary_action: RecognizedAction = RecognizedAction()
    secondary_action: RecognizedAction = RecognizedAction()
    semantic: SemanticInference = SemanticInference()
    left_hand_state: str = "UNKNOWN"
    right_hand_state: str = "UNKNOWN"
    body_motion_level: float = 0.0
    motion_salience: float = 0.0
    attention_target_candidate: str = "NONE"
    action_confidence: float = 0.0
    novelty: float = 0.0
    social_salience: float = 0.0
    behavior_intent: BehaviorIntent = BehaviorIntent.IGNORE
    current_episode_id: str = ""
    routine_candidate: str = ""
    last_significant_event: SemanticEventType | None = None
    observed_facts: tuple[Evidence, ...] = ()
    inferred_context: tuple[SemanticInference, ...] = ()


@dataclass(frozen=True, slots=True)
class UnderstandingMetrics:
    action_latency_ms: float = 0.0
    semantic_latency_ms: float = 0.0
    pipeline_latency_ms: float = 0.0
    event_rate_hz: float = 0.0
    false_transition_rate: float = 0.0
    unknown_ratio: float = 0.0
    behavior_reaction_rate: float = 0.0
    reaction_suppression_rate: float = 0.0
    routine_candidates: int = 0
    dropped_updates: int = 0
    cpu_percent: float | None = None
    ram_mb: float | None = None


@dataclass(frozen=True, slots=True)
class UnderstandingSnapshot:
    timestamp: float = 0.0
    state: HumanUnderstandingState = HumanUnderstandingState()
    events: tuple[SemanticHumanEvent, ...] = ()
    episode: Episode | None = None
    routines: tuple[RoutinePattern, ...] = ()
    metrics: UnderstandingMetrics = UnderstandingMetrics()
    provider_available: bool = True
    provider_name: str = "temporal-rules-v1"
    error: str | None = None
