from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from vale.scene.models import (
    BoundingBox,
    CameraPose,
    ObjectDetection,
    ObjectMobility,
    SceneObject,
    TrackState,
)


def intersection_over_union(left: BoundingBox, right: BoundingBox) -> float:
    x1 = max(left.x, right.x)
    y1 = max(left.y, right.y)
    x2 = min(left.x + left.width, right.x + right.width)
    y2 = min(left.y + left.height, right.y + right.height)
    intersection = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = left.area + right.area - intersection
    return 0.0 if union <= 0.0 else intersection / union


def zone_for(box: BoundingBox) -> str:
    x, _ = box.center
    return "left" if x < 0.34 else "right" if x > 0.66 else "front"


class ObjectTracker:
    def __init__(
        self,
        minimum_iou: float = 0.25,
        confirmation_frames: int = 2,
        lost_timeout_seconds: float = 1.5,
    ) -> None:
        self.minimum_iou = minimum_iou
        self.confirmation_frames = confirmation_frames
        self.lost_timeout_seconds = lost_timeout_seconds
        self._tracks: dict[str, SceneObject] = {}
        self._counters: defaultdict[str, int] = defaultdict(int)

    def clear(self) -> None:
        self._tracks.clear()
        self._counters.clear()

    def update(
        self,
        detections: tuple[ObjectDetection, ...],
        timestamp: float,
        camera: CameraPose | None = None,
    ) -> tuple[SceneObject, ...]:
        camera = CameraPose() if camera is None else camera
        unmatched = set(self._tracks)
        for detection in sorted(detections, key=lambda item: item.confidence, reverse=True):
            candidate = self._best_match(detection, unmatched)
            if candidate is None:
                self._create(detection, camera)
                continue
            previous = self._tracks[candidate]
            unmatched.discard(candidate)
            dt = max(0.001, detection.timestamp - previous.last_seen_at)
            old_x, old_y = previous.box.center
            new_x, new_y = detection.box.center
            velocity = ((new_x - old_x) / dt, (new_y - old_y) / dt)
            mobility = previous.mobility
            if abs(velocity[0]) + abs(velocity[1]) > 0.06:
                mobility = ObjectMobility.MOVABLE
            self._tracks[candidate] = replace(
                previous,
                confidence=detection.confidence,
                box=detection.box,
                last_seen_at=detection.timestamp,
                observation_count=previous.observation_count + 1,
                state=TrackState.CONFIRMED
                if previous.observation_count + 1 >= self.confirmation_frames
                else TrackState.TENTATIVE,
                depth=detection.depth,
                depth_confidence=detection.depth_confidence,
                mobility=mobility,
                angular_position_deg=camera.angular_position(detection.box.center),
                zone_id=zone_for(detection.box),
                velocity=velocity,
                provider=detection.provider,
            )
        for object_id in unmatched:
            track = self._tracks[object_id]
            if timestamp - track.last_seen_at > self.lost_timeout_seconds:
                self._tracks[object_id] = replace(track, state=TrackState.LOST)
        expired = [
            object_id
            for object_id, track in self._tracks.items()
            if timestamp - track.last_seen_at > self.lost_timeout_seconds * 4.0
        ]
        for object_id in expired:
            del self._tracks[object_id]
        return tuple(sorted(self._tracks.values(), key=lambda item: item.object_id))

    def _best_match(self, detection: ObjectDetection, available: set[str]) -> str | None:
        best_id: str | None = None
        best_score = self.minimum_iou
        for object_id in available:
            track = self._tracks[object_id]
            if track.label != detection.label or track.state is TrackState.LOST:
                continue
            score = intersection_over_union(track.box, detection.box)
            if score >= best_score:
                best_id, best_score = object_id, score
        return best_id

    def _create(self, detection: ObjectDetection, camera: CameraPose) -> None:
        slug = detection.label.casefold().replace(" ", "-")
        self._counters[slug] += 1
        object_id = f"{slug}-{self._counters[slug]:03d}"
        self._tracks[object_id] = SceneObject(
            object_id,
            detection.label,
            detection.confidence,
            detection.box,
            detection.timestamp,
            detection.timestamp,
            1,
            TrackState.CONFIRMED if self.confirmation_frames <= 1 else TrackState.TENTATIVE,
            detection.depth,
            detection.depth_confidence,
            ObjectMobility.UNKNOWN,
            camera.angular_position(detection.box.center),
            zone_for(detection.box),
            provider=detection.provider,
        )
