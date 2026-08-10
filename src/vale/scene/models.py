from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType


class SceneCoordinateSpace(StrEnum):
    NORMALIZED_IMAGE = "NORMALIZED_IMAGE"
    CAMERA_ANGULAR = "CAMERA_ANGULAR"
    RELATIVE_DEPTH = "RELATIVE_DEPTH"
    CALIBRATED_WORLD = "CALIBRATED_WORLD"


class RelativeDepth(StrEnum):
    VERY_NEAR = "VERY_NEAR"
    NEAR = "NEAR"
    MID = "MID"
    FAR = "FAR"
    BACKGROUND = "BACKGROUND"
    UNKNOWN = "UNKNOWN"


class ObjectMobility(StrEnum):
    STATIC = "STATIC"
    MOVABLE = "MOVABLE"
    UNKNOWN = "UNKNOWN"


class TrackState(StrEnum):
    TENTATIVE = "TENTATIVE"
    CONFIRMED = "CONFIRMED"
    LOST = "LOST"


class NodeType(StrEnum):
    PERSON = "PERSON"
    OBJECT = "OBJECT"
    ZONE = "ZONE"


class RelationType(StrEnum):
    LEFT_OF = "LEFT_OF"
    RIGHT_OF = "RIGHT_OF"
    ABOVE = "ABOVE"
    BELOW = "BELOW"
    NEAR = "NEAR"
    FAR = "FAR"
    IN_FRONT_OF = "IN_FRONT_OF"
    BEHIND = "BEHIND"
    OVERLAPPING = "OVERLAPPING"
    ON = "ON"
    INSIDE = "INSIDE"
    NEAR_HAND = "NEAR_HAND"
    HELD_BY = "HELD_BY"
    TOUCHED_BY = "TOUCHED_BY"
    POINTED_AT_BY = "POINTED_AT_BY"
    LOOKED_AT_BY = "LOOKED_AT_BY"


class InteractionType(StrEnum):
    REACHING = "REACHING"
    TOUCHING = "TOUCHING"
    PICKING = "PICKING"
    HOLDING = "HOLDING"
    MOVING = "MOVING"
    PUTTING = "PUTTING"
    HANDING = "HANDING"
    OBJECT_TO_FACE = "OBJECT_TO_FACE"
    OBJECT_TO_MOUTH = "OBJECT_TO_MOUTH"


class SceneChangeType(StrEnum):
    OBJECT_APPEARED = "OBJECT_APPEARED"
    OBJECT_DISAPPEARED = "OBJECT_DISAPPEARED"
    OBJECT_MOVED = "OBJECT_MOVED"
    RELATION_CHANGED = "RELATION_CHANGED"


class EvidenceType(StrEnum):
    DETECTION = "DETECTION"
    DEPTH = "DEPTH"
    TRACK = "TRACK"
    SEMANTIC = "SEMANTIC"
    VLM = "VLM"
    TEMPORAL_RULE = "TEMPORAL_RULE"


@dataclass(frozen=True, slots=True)
class Evidence:
    source: str
    timestamp: float
    confidence: float
    type: EvidenceType
    claim: str
    object_id: str | None = None
    stale_after_seconds: float = 8.0

    def relevant_at(self, timestamp: float) -> bool:
        return (
            timestamp >= self.timestamp and timestamp - self.timestamp <= self.stale_after_seconds
        )


class ExpressionCue(StrEnum):
    NEUTRAL = "NEUTRAL"
    SMILE = "SMILE"
    FROWN = "FROWN"
    SURPRISE_LIKE = "SURPRISE_LIKE"
    TENSION_LIKE = "TENSION_LIKE"
    EYES_WIDE = "EYES_WIDE"
    EYES_NARROWED = "EYES_NARROWED"
    MOUTH_OPEN = "MOUTH_OPEN"
    BROW_RAISED = "BROW_RAISED"


@dataclass(frozen=True, slots=True)
class BoundingBox:
    x: float
    y: float
    width: float
    height: float
    space: SceneCoordinateSpace = SceneCoordinateSpace.NORMALIZED_IMAGE

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.width / 2.0, self.y + self.height / 2.0

    @property
    def area(self) -> float:
        return max(0.0, self.width) * max(0.0, self.height)


@dataclass(frozen=True, slots=True)
class CameraPose:
    horizontal_fov_deg: float = 70.0
    vertical_fov_deg: float = 43.0
    pan_deg: float = 0.0
    tilt_deg: float = 0.0
    calibrated: bool = False

    def angular_position(self, point: tuple[float, float]) -> tuple[float, float]:
        x, y = point
        return (
            self.pan_deg + (x - 0.5) * self.horizontal_fov_deg,
            self.tilt_deg + (0.5 - y) * self.vertical_fov_deg,
        )


@dataclass(frozen=True, slots=True)
class ObjectDetection:
    timestamp: float
    label: str
    confidence: float
    box: BoundingBox
    provider: str = "unknown"
    depth: RelativeDepth = RelativeDepth.UNKNOWN
    depth_confidence: float = 0.0
    depth_source: str = "unavailable"


@dataclass(frozen=True, slots=True)
class SceneObject:
    object_id: str
    label: str
    confidence: float
    box: BoundingBox
    first_seen_at: float
    last_seen_at: float
    observation_count: int
    state: TrackState
    depth: RelativeDepth = RelativeDepth.UNKNOWN
    depth_confidence: float = 0.0
    mobility: ObjectMobility = ObjectMobility.UNKNOWN
    angular_position_deg: tuple[float, float] = (0.0, 0.0)
    zone_id: str = "front"
    velocity: tuple[float, float] = (0.0, 0.0)
    provider: str = "unknown"


@dataclass(frozen=True, slots=True)
class SceneZone:
    zone_id: str
    label: str
    bounds: BoundingBox
    confidence: float
    inferred: bool = False
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SceneRelation:
    source_id: str
    target_id: str
    type: RelationType
    confidence: float
    timestamp: float
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SceneInteraction:
    interaction_id: str
    person_id: str
    object_id: str
    type: InteractionType
    confidence: float
    started_at: float
    last_seen_at: float
    evidence_frames: int
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PointingRay:
    person_id: str
    timestamp: float
    origin: tuple[float, float]
    direction: tuple[float, float]
    confidence: float
    target_object_id: str | None = None
    target_zone_id: str | None = None
    fallback_direction: str | None = None


@dataclass(frozen=True, slots=True)
class ExpressionObservation:
    timestamp: float
    face_track_id: str
    candidates: Mapping[ExpressionCue, float]
    action_units: Mapping[str, float] = field(default_factory=dict)
    confidence: float = 0.0
    quality: float = 0.0
    occlusion: float = 0.0
    head_pose: tuple[float, float, float] = (0.0, 0.0, 0.0)
    source: str = "unknown"

    def __post_init__(self) -> None:
        object.__setattr__(self, "candidates", MappingProxyType(dict(self.candidates)))
        object.__setattr__(self, "action_units", MappingProxyType(dict(self.action_units)))


@dataclass(frozen=True, slots=True)
class ExpressionEvent:
    timestamp: float
    face_track_id: str
    cue: ExpressionCue
    confidence: float
    duration_seconds: float
    social_salience: float
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class SceneChange:
    change_id: str
    timestamp: float
    type: SceneChangeType
    object_id: str
    confidence: float
    description: str
    confirmed_frames: int


@dataclass(frozen=True, slots=True)
class GraphNode:
    node_id: str
    type: NodeType
    label: str
    confidence: float


@dataclass(frozen=True, slots=True)
class SceneGraph:
    timestamp: float = 0.0
    nodes: tuple[GraphNode, ...] = ()
    edges: tuple[SceneRelation, ...] = ()


@dataclass(frozen=True, slots=True)
class SceneSnapshot:
    timestamp: float = 0.0
    objects: tuple[SceneObject, ...] = ()
    zones: tuple[SceneZone, ...] = ()
    graph: SceneGraph = SceneGraph()
    interactions: tuple[SceneInteraction, ...] = ()
    pointing: tuple[PointingRay, ...] = ()
    expressions: tuple[ExpressionEvent, ...] = ()
    changes: tuple[SceneChange, ...] = ()
    provider_name: str = "disabled"
    provider_available: bool = False
    relative_depth_only: bool = True
    privacy_active: bool = False
    error: str | None = None
