from __future__ import annotations

from dataclasses import replace

from vale.telemetry.metrics import calculate_metrics
from vale.telemetry.recorder import TelemetryRecorder, TelemetrySample
from vale.telemetry.replay import (
    interpret_human_replay,
    load_human_geometry_replay,
    load_scene_metadata_replay,
    load_target_replay,
    replay_understanding,
)


def sample(timestamp: float, target_x: float | None, pan: float) -> TelemetrySample:
    return TelemetrySample(
        timestamp,
        target_x,
        0.0 if target_x is not None else None,
        0.1,
        "TRACKING" if target_x is not None else "TARGET_LOST",
        "LOCKED",
        pan,
        90.0,
        pan,
        90.0,
        1.0,
        0.0,
        2.0,
        0.0,
        target_x == 0.0,
    )


def test_recording_replay_and_metrics(tmp_path) -> None:  # type: ignore[no-untyped-def]
    recorder = TelemetryRecorder(tmp_path)
    path = recorder.start()
    samples = [sample(0.0, 0.2, 90.0), sample(1.0, 0.0, 92.0), sample(2.0, None, 92.0)]
    for item in samples:
        recorder.append(item)
    recorder.stop()
    replay = load_target_replay(path)
    assert replay[0] is not None and replay[0].center_x_normalized == 0.2
    assert replay[-1] is None
    metrics = calculate_metrics(samples)
    assert metrics.target_losses == 1
    assert metrics.maximum_velocity_deg_s == 1.0


def test_human_geometry_replay_contains_no_image(tmp_path) -> None:  # type: ignore[no-untyped-def]
    recorder = TelemetryRecorder(tmp_path)
    path = recorder.start()
    item = sample(1.0, 0.1, 91.0)
    human_item = replace(
        item,
        person_visible=True,
        person_id="person-7",
        body_center_x=0.45,
        body_center_y=0.55,
        body_scale=0.7,
        pose_confidence=0.91,
        primary_action="WALKING",
        action_confidence=0.82,
        novelty=0.7,
        behavior_intent="FOLLOW_PERSON",
    )
    recorder.append(human_item)
    recorder.stop()
    replay = load_human_geometry_replay(path)
    assert replay[0] is not None
    assert replay[0].person_id == "person-7"
    assert interpret_human_replay(replay)[0].confidence == 0.91
    cognitive = replay_understanding(path)
    assert cognitive[0].state.person_id == "person-7"
    assert cognitive[0].state.pose_confidence == 0.91


def test_scene_metadata_replay_contains_no_pixels(tmp_path) -> None:  # type: ignore[no-untyped-def]
    recorder = TelemetryRecorder(tmp_path)
    path = recorder.start()
    recorder.append(
        replace(
            sample(1.0, 0.1, 91.0),
            scene_object_count=3,
            scene_relation_count=7,
            pointing_target="cup-001",
            expression_cue="SMILE",
        )
    )
    recorder.stop()
    scene = load_scene_metadata_replay(path)[0]
    assert scene["object_count"] == 3
    assert scene["pointing_target"] == "cup-001"
    assert "image" not in scene and "pixels" not in scene
