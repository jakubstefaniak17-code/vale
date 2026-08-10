from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

from vale.perception.models import HumanObservation
from vale.scene.models import (
    InteractionType,
    PointingRay,
    RelationType,
    RelativeDepth,
    SceneChange,
    SceneChangeType,
    SceneInteraction,
    SceneObject,
    SceneRelation,
    TrackState,
)


def _distance(left: tuple[float, float], right: tuple[float, float]) -> float:
    return math.hypot(left[0] - right[0], left[1] - right[1])


class PointingResolver:
    def resolve(
        self,
        human: HumanObservation | None,
        objects: tuple[SceneObject, ...],
        timestamp: float,
    ) -> tuple[PointingRay, ...]:
        if human is None:
            return ()
        rays: list[PointingRay] = []
        for side in ("left", "right"):
            wrist = human.point(f"{side}_wrist")
            index = human.point(f"{side}_index")
            elbow = human.point(f"{side}_elbow")
            if wrist is None:
                continue
            endpoint = index if index is not None else wrist
            origin = (wrist.x, wrist.y) if elbow is None else (elbow.x, elbow.y)
            direction = (endpoint.x - origin[0], endpoint.y - origin[1])
            norm = math.hypot(*direction)
            if norm < 0.04:
                continue
            unit = direction[0] / norm, direction[1] / norm
            target, score = self._target(origin, unit, objects)
            fallback = "right" if unit[0] > 0.35 else "left" if unit[0] < -0.35 else "front"
            rays.append(
                PointingRay(
                    human.person_id,
                    timestamp,
                    origin,
                    unit,
                    min(1.0, endpoint.confidence * (1.0 if index is not None else 0.65)),
                    None if target is None else target.object_id,
                    None if target is not None else fallback,
                    fallback,
                )
            )
        return tuple(rays)

    @staticmethod
    def _target(
        origin: tuple[float, float],
        direction: tuple[float, float],
        objects: tuple[SceneObject, ...],
    ) -> tuple[SceneObject | None, float]:
        best: SceneObject | None = None
        best_score = 0.0
        for item in objects:
            if item.state is TrackState.LOST or item.label == "person":
                continue
            cx, cy = item.box.center
            vx, vy = cx - origin[0], cy - origin[1]
            forward = vx * direction[0] + vy * direction[1]
            if forward <= 0.0:
                continue
            perpendicular = abs(vx * direction[1] - vy * direction[0])
            tolerance = max(item.box.width, item.box.height) * 0.65 + 0.04
            score = max(0.0, 1.0 - perpendicular / tolerance) / (1.0 + forward * 0.2)
            if score > best_score and perpendicular <= tolerance:
                best, best_score = item, score
        return best, best_score


@dataclass(slots=True)
class _InteractionEvidence:
    kind: InteractionType
    started_at: float
    last_seen_at: float
    frames: int


class HumanObjectInteractionEngine:
    def __init__(self, confirmation_frames: int = 2) -> None:
        self.confirmation_frames = confirmation_frames
        self._evidence: dict[tuple[str, str], _InteractionEvidence] = {}

    def clear(self) -> None:
        self._evidence.clear()

    def update(
        self,
        human: HumanObservation | None,
        objects: tuple[SceneObject, ...],
        timestamp: float,
        hand_depths: tuple[RelativeDepth, ...] = (),
    ) -> tuple[SceneInteraction, ...]:
        if human is None:
            self._evidence.clear()
            return ()
        hands = [point for name in ("left_wrist", "right_wrist") if (point := human.point(name))]
        face = human.face_center
        current: set[tuple[str, str]] = set()
        for item in objects:
            if item.state is TrackState.LOST or item.label == "person":
                continue
            center = item.box.center
            hand_distance = min(
                (_distance((hand.x, hand.y), center) for hand in hands), default=9.0
            )
            threshold = max(0.07, min(0.18, max(item.box.width, item.box.height) * 0.7))
            if hand_distance > threshold:
                continue
            if self._depth_mismatch(item.depth, hand_depths):
                continue
            speed = abs(item.velocity[0]) + abs(item.velocity[1])
            face_distance = 9.0 if face is None else _distance((face.x, face.y), center)
            kind = (
                InteractionType.OBJECT_TO_MOUTH
                if face_distance < 0.09
                else InteractionType.OBJECT_TO_FACE
                if face_distance < 0.15
                else InteractionType.HOLDING
                if speed > 0.03
                else InteractionType.TOUCHING
            )
            key = human.person_id, item.object_id
            current.add(key)
            evidence = self._evidence.get(key)
            if evidence is None or evidence.kind is not kind:
                evidence = _InteractionEvidence(kind, timestamp, timestamp, 1)
            else:
                evidence.last_seen_at = timestamp
                evidence.frames += 1
            self._evidence[key] = evidence
        stale = [key for key in self._evidence if key not in current]
        for key in stale:
            del self._evidence[key]
        output: list[SceneInteraction] = []
        for (person_id, object_id), evidence in self._evidence.items():
            if evidence.frames < self.confirmation_frames:
                continue
            output.append(
                SceneInteraction(
                    f"{person_id}:{object_id}:{evidence.kind.value}",
                    person_id,
                    object_id,
                    evidence.kind,
                    min(0.95, 0.55 + evidence.frames * 0.08),
                    evidence.started_at,
                    evidence.last_seen_at,
                    evidence.frames,
                    ("hand-object proximity", "temporal confirmation"),
                )
            )
        return tuple(output)

    @staticmethod
    def _depth_mismatch(
        object_depth: RelativeDepth, hand_depths: tuple[RelativeDepth, ...]
    ) -> bool:
        order = {
            RelativeDepth.VERY_NEAR: 0,
            RelativeDepth.NEAR: 1,
            RelativeDepth.MID: 2,
            RelativeDepth.FAR: 3,
            RelativeDepth.BACKGROUND: 4,
        }
        if object_depth not in order or not hand_depths:
            return False
        known = [depth for depth in hand_depths if depth in order]
        return bool(known) and min(abs(order[object_depth] - order[depth]) for depth in known) >= 2

    @staticmethod
    def relations(
        interactions: tuple[SceneInteraction, ...], timestamp: float
    ) -> tuple[SceneRelation, ...]:
        mapping = {
            InteractionType.TOUCHING: RelationType.TOUCHED_BY,
            InteractionType.HOLDING: RelationType.HELD_BY,
            InteractionType.OBJECT_TO_FACE: RelationType.HELD_BY,
            InteractionType.OBJECT_TO_MOUTH: RelationType.HELD_BY,
        }
        return tuple(
            SceneRelation(
                item.object_id,
                item.person_id,
                mapping.get(item.type, RelationType.NEAR_HAND),
                item.confidence,
                timestamp,
                item.evidence,
            )
            for item in interactions
        )


class SceneChangeDetector:
    def __init__(self, confirmation_frames: int = 2, movement_threshold: float = 0.10) -> None:
        self.confirmation_frames = confirmation_frames
        self.movement_threshold = movement_threshold
        self._previous: dict[str, SceneObject] = {}
        self._counts: defaultdict[tuple[SceneChangeType, str], int] = defaultdict(int)
        self._serial = 0

    def clear(self) -> None:
        self._previous.clear()
        self._counts.clear()

    def update(self, objects: tuple[SceneObject, ...], timestamp: float) -> tuple[SceneChange, ...]:
        current = {item.object_id: item for item in objects if item.state is not TrackState.LOST}
        candidates: list[tuple[SceneChangeType, str, str]] = []
        for object_id, item in current.items():
            previous = self._previous.get(object_id)
            if previous is None and item.state is TrackState.CONFIRMED:
                candidates.append(
                    (SceneChangeType.OBJECT_APPEARED, object_id, f"{item.label} appeared")
                )
            elif (
                previous is not None
                and _distance(previous.box.center, item.box.center) >= self.movement_threshold
            ):
                candidates.append((SceneChangeType.OBJECT_MOVED, object_id, f"{item.label} moved"))
        for object_id, previous in self._previous.items():
            if object_id not in current:
                candidates.append(
                    (SceneChangeType.OBJECT_DISAPPEARED, object_id, f"{previous.label} disappeared")
                )
        active_keys = {(kind, object_id) for kind, object_id, _ in candidates}
        for key in list(self._counts):
            if key not in active_keys:
                del self._counts[key]
        output: list[SceneChange] = []
        for kind, object_id, description in candidates:
            key = kind, object_id
            self._counts[key] += 1
            if self._counts[key] == self.confirmation_frames:
                self._serial += 1
                output.append(
                    SceneChange(
                        f"change-{self._serial:05d}",
                        timestamp,
                        kind,
                        object_id,
                        0.8,
                        description,
                        self._counts[key],
                    )
                )
                if kind is SceneChangeType.OBJECT_DISAPPEARED:
                    self._previous.pop(object_id, None)
                elif object_id in current:
                    self._previous[object_id] = current[object_id]
        candidate_objects = {object_id for _, object_id, _ in candidates}
        for object_id, item in current.items():
            if object_id in self._previous and object_id not in candidate_objects:
                self._previous[object_id] = item
        return tuple(output)
