from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType


class CoordinateSpace(StrEnum):
    NORMALIZED_IMAGE = "NORMALIZED_IMAGE"
    WORLD_METERS = "WORLD_METERS"


@dataclass(frozen=True, slots=True)
class Landmark:
    x: float
    y: float
    z: float = 0.0
    visibility: float = 1.0
    presence: float = 1.0
    space: CoordinateSpace = CoordinateSpace.NORMALIZED_IMAGE

    @property
    def confidence(self) -> float:
        return max(0.0, min(1.0, min(self.visibility, self.presence)))


@dataclass(frozen=True, slots=True)
class RawHumanDetection:
    timestamp: float
    confidence: float
    landmarks: Mapping[str, Landmark]
    world_landmarks: Mapping[str, Landmark] = field(default_factory=dict)
    left_hand: tuple[Landmark, ...] = ()
    right_hand: tuple[Landmark, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "landmarks", MappingProxyType(dict(self.landmarks)))
        object.__setattr__(self, "world_landmarks", MappingProxyType(dict(self.world_landmarks)))


@dataclass(frozen=True, slots=True)
class HumanObservation:
    person_id: str
    timestamp: float
    confidence: float
    body_center_x: float
    body_center_y: float
    body_width: float
    body_height: float
    apparent_scale: float
    landmarks: Mapping[str, Landmark]
    world_landmarks: Mapping[str, Landmark] = field(default_factory=dict)
    left_hand: tuple[Landmark, ...] = ()
    right_hand: tuple[Landmark, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "landmarks", MappingProxyType(dict(self.landmarks)))
        object.__setattr__(self, "world_landmarks", MappingProxyType(dict(self.world_landmarks)))

    def point(self, name: str, minimum_confidence: float = 0.35) -> Landmark | None:
        point = self.landmarks.get(name)
        return point if point is not None and point.confidence >= minimum_confidence else None

    def world_point(self, name: str, minimum_confidence: float = 0.35) -> Landmark | None:
        point = self.world_landmarks.get(name)
        return point if point is not None and point.confidence >= minimum_confidence else None

    @property
    def head_center(self) -> Landmark | None:
        return average_landmarks(
            self,
            ("nose", "left_eye", "right_eye", "left_ear", "right_ear"),
        )

    @property
    def face_center(self) -> Landmark | None:
        return self.head_center

    @property
    def torso_center(self) -> Landmark | None:
        return average_landmarks(
            self,
            ("left_shoulder", "right_shoulder", "left_hip", "right_hip"),
        )

    def with_person_id(self, person_id: str) -> HumanObservation:
        return replace(self, person_id=person_id)


def average_landmarks(
    observation: HumanObservation,
    names: tuple[str, ...],
    minimum_confidence: float = 0.35,
) -> Landmark | None:
    points = [
        point
        for name in names
        if (point := observation.point(name, minimum_confidence)) is not None
    ]
    if not points:
        return None
    count = float(len(points))
    return Landmark(
        sum(point.x for point in points) / count,
        sum(point.y for point in points) / count,
        sum(point.z for point in points) / count,
        sum(point.visibility for point in points) / count,
        sum(point.presence for point in points) / count,
    )


def observation_from_detection(
    detection: RawHumanDetection,
    person_id: str = "unassigned",
) -> HumanObservation:
    visible = [point for point in detection.landmarks.values() if point.confidence >= 0.35]
    if not visible:
        return HumanObservation(
            person_id,
            detection.timestamp,
            0.0,
            0.5,
            0.5,
            0.0,
            0.0,
            0.0,
            detection.landmarks,
            detection.world_landmarks,
            detection.left_hand,
            detection.right_hand,
        )
    minimum_x = min(point.x for point in visible)
    maximum_x = max(point.x for point in visible)
    minimum_y = min(point.y for point in visible)
    maximum_y = max(point.y for point in visible)
    width = max(0.0, maximum_x - minimum_x)
    height = max(0.0, maximum_y - minimum_y)
    return HumanObservation(
        person_id,
        detection.timestamp,
        detection.confidence,
        (minimum_x + maximum_x) / 2.0,
        (minimum_y + maximum_y) / 2.0,
        width,
        height,
        max(width, height),
        detection.landmarks,
        detection.world_landmarks,
        detection.left_hand,
        detection.right_hand,
    )


class ActivityState(StrEnum):
    UNKNOWN = "UNKNOWN"
    STANDING = "STANDING"
    TRANSITION_TO_SIT = "SIT_DOWN"
    SITTING = "SITTING"
    TRANSITION_TO_STAND = "STAND_UP"
    CROUCHING = "CROUCHING"
    STATIONARY = "STATIONARY"
    MOVING = "MOVING"
    WALKING = "WALKING"
    LEANING = "LEANING"
    APPROACHING = "APPROACHING"
    MOVING_AWAY = "MOVING_AWAY"


class GestureType(StrEnum):
    NONE = "NONE"
    LEFT_HAND_RAISED = "LEFT_HAND_RAISED"
    RIGHT_HAND_RAISED = "RIGHT_HAND_RAISED"
    BOTH_HANDS_RAISED = "BOTH_HANDS_RAISED"
    WAVE_LEFT = "WAVE_LEFT"
    WAVE_RIGHT = "WAVE_RIGHT"
    POINTING_LEFT = "POINTING_LEFT"
    POINTING_RIGHT = "POINTING_RIGHT"
    POINTING_FORWARD = "POINTING_FORWARD"
    UNKNOWN_GESTURE = "UNKNOWN_GESTURE"


class HumanEventType(StrEnum):
    PERSON_ENTERED = "PERSON_ENTERED"
    PERSON_LEFT = "PERSON_LEFT"
    STARTED_WALKING = "STARTED_WALKING"
    STOPPED_WALKING = "STOPPED_WALKING"
    SIT_DOWN_STARTED = "SIT_DOWN_STARTED"
    SAT_DOWN = "SAT_DOWN"
    STAND_UP_STARTED = "STAND_UP_STARTED"
    STOOD_UP = "STOOD_UP"
    APPROACHING = "APPROACHING"
    MOVING_AWAY = "MOVING_AWAY"
    SUDDEN_MOVEMENT = "SUDDEN_MOVEMENT"
    GESTURE = "GESTURE"


@dataclass(frozen=True, slots=True)
class HumanEvent:
    timestamp: float
    person_id: str
    type: HumanEventType
    confidence: float
    metadata: Mapping[str, str | float | bool] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class HumanState:
    activity: ActivityState = ActivityState.UNKNOWN
    gesture: GestureType = GestureType.NONE
    confidence: float = 0.0
    motion_salience: float = 0.0
    body_velocity_x: float = 0.0
    body_velocity_y: float = 0.0
    started_at: float = 0.0
    last_confirmed_at: float = 0.0


class AttentionTargetType(StrEnum):
    NONE = "NONE"
    FACE = "FACE"
    HEAD = "HEAD"
    UPPER_TORSO = "UPPER_TORSO"
    BODY_CENTER = "BODY_CENTER"
    LEFT_HAND = "LEFT_HAND"
    RIGHT_HAND = "RIGHT_HAND"
    BODY_MOVEMENT = "BODY_MOVEMENT"
    OBJECT = "OBJECT"
    POINTING_TARGET = "POINTING_TARGET"
    ZONE = "ZONE"


@dataclass(frozen=True, slots=True)
class HumanAttentionTarget:
    type: AttentionTargetType
    gaze_x: float
    gaze_y: float
    head_x: float
    head_y: float
    confidence: float


@dataclass(frozen=True, slots=True)
class ProviderMetrics:
    pose_fps: float = 0.0
    pose_latency_ms: float = 0.0
    hand_latency_ms: float = 0.0
    pipeline_latency_ms: float = 0.0
    dropped_frames: int = 0
    camera_fps: float = 0.0
