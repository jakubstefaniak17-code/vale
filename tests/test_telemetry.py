from __future__ import annotations

from vale.telemetry.metrics import calculate_metrics
from vale.telemetry.recorder import TelemetryRecorder, TelemetrySample
from vale.telemetry.replay import load_target_replay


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
