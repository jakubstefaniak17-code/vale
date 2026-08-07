from __future__ import annotations

from vale.scene.models import BoundingBox, CameraPose, ObjectDetection, TrackState
from vale.scene.tracking import ObjectTracker, intersection_over_union, zone_for


def detection(timestamp: float, x: float, label: str = "cup") -> ObjectDetection:
    return ObjectDetection(timestamp, label, 0.9, BoundingBox(x, 0.4, 0.12, 0.18), "test")


def test_iou_and_zone_geometry() -> None:
    assert intersection_over_union(BoundingBox(0, 0, 0.5, 0.5), BoundingBox(0, 0, 0.5, 0.5)) == 1
    assert zone_for(BoundingBox(0.05, 0.3, 0.1, 0.1)) == "left"
    assert zone_for(BoundingBox(0.75, 0.3, 0.1, 0.1)) == "right"


def test_track_id_persists_and_camera_angle_is_recorded() -> None:
    tracker = ObjectTracker(confirmation_frames=2)
    first = tracker.update((detection(1.0, 0.2),), 1.0, CameraPose(pan_deg=10.0))
    second = tracker.update((detection(1.1, 0.21),), 1.1, CameraPose(pan_deg=10.0))
    assert first[0].object_id == second[0].object_id == "cup-001"
    assert second[0].state is TrackState.CONFIRMED
    assert second[0].angular_position_deg[0] < 10.0


def test_track_becomes_lost_after_timeout_and_clear_forgets_ids() -> None:
    tracker = ObjectTracker(confirmation_frames=1, lost_timeout_seconds=0.5)
    tracker.update((detection(1.0, 0.2),), 1.0)
    lost = tracker.update((), 1.6)
    assert lost[0].state is TrackState.LOST
    tracker.clear()
    fresh = tracker.update((detection(2.0, 0.2),), 2.0)
    assert fresh[0].object_id == "cup-001"
