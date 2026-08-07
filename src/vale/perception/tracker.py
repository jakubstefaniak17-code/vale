from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import hypot

from vale.perception.models import HumanObservation, RawHumanDetection, observation_from_detection


@dataclass(slots=True)
class PersonTrack:
    person_id: str
    first_seen: float
    last_seen: float
    observations: deque[HumanObservation] = field(default_factory=lambda: deque(maxlen=90))
    body_centroid: tuple[float, float] = (0.5, 0.5)
    apparent_scale: float = 0.0
    pose_confidence: float = 0.0
    motion_velocity: tuple[float, float] = (0.0, 0.0)
    activity_state: str = "UNKNOWN"

    def add(self, observation: HumanObservation) -> None:
        if self.observations:
            previous = self.observations[-1]
            dt = max(0.001, observation.timestamp - previous.timestamp)
            self.motion_velocity = (
                (observation.body_center_x - previous.body_center_x) / dt,
                (observation.body_center_y - previous.body_center_y) / dt,
            )
        self.observations.append(observation)
        self.last_seen = observation.timestamp
        self.body_centroid = (observation.body_center_x, observation.body_center_y)
        self.apparent_scale = observation.apparent_scale
        self.pose_confidence = observation.confidence


class PersonTracker:
    """Session-local primary-person tracker; person IDs are not identities."""

    def __init__(self, lost_timeout_seconds: float = 1.0, switch_margin: float = 0.18) -> None:
        self.lost_timeout_seconds = lost_timeout_seconds
        self.switch_margin = switch_margin
        self._next_id = 1
        self.primary: PersonTrack | None = None

    def update(
        self,
        detections: tuple[RawHumanDetection, ...] | list[RawHumanDetection],
        now: float,
    ) -> HumanObservation | None:
        candidates = [observation_from_detection(item) for item in detections]
        if not candidates:
            if (
                self.primary is not None
                and now - self.primary.last_seen > self.lost_timeout_seconds
            ):
                self.primary = None
            return None

        selected = self._select(candidates)
        if self.primary is None:
            person_id = f"person-{self._next_id}"
            self._next_id += 1
            selected = selected.with_person_id(person_id)
            self.primary = PersonTrack(person_id, now, now)
        else:
            selected = selected.with_person_id(self.primary.person_id)
        self.primary.add(selected)
        return selected

    def set_activity(self, activity: str) -> None:
        if self.primary is not None:
            self.primary.activity_state = activity

    def clear(self) -> None:
        self.primary = None

    def _select(self, candidates: list[HumanObservation]) -> HumanObservation:
        def score(candidate: HumanObservation) -> float:
            center_score = 1.0 - min(
                1.0, hypot(candidate.body_center_x - 0.5, candidate.body_center_y - 0.5)
            )
            face_score = 1.0 if candidate.face_center is not None else 0.0
            continuity = 0.0
            if self.primary is not None:
                distance = hypot(
                    candidate.body_center_x - self.primary.body_centroid[0],
                    candidate.body_center_y - self.primary.body_centroid[1],
                )
                scale_delta = abs(candidate.apparent_scale - self.primary.apparent_scale)
                continuity = max(0.0, 1.0 - distance * 3.0 - scale_delta)
            return (
                continuity * 0.42
                + face_score * 0.18
                + candidate.confidence * 0.22
                + center_score * 0.18
            )

        ranked = sorted(candidates, key=score, reverse=True)
        return ranked[0]
