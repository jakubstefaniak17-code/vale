from __future__ import annotations

from dataclasses import dataclass

from vale.telemetry.recorder import TelemetrySample


@dataclass(frozen=True, slots=True)
class SessionMetrics:
    movements_per_minute: float
    mean_movement_amplitude_deg: float
    direction_changes_per_minute: float
    deadzone_ratio: float
    mean_absolute_tracking_error: float
    maximum_velocity_deg_s: float
    maximum_acceleration_deg_s2: float
    target_losses: int
    jitter_score: float


def calculate_metrics(samples: list[TelemetrySample]) -> SessionMetrics:
    if len(samples) < 2:
        return SessionMetrics(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 0.0)
    duration = max(0.001, samples[-1].timestamp - samples[0].timestamp)
    minutes = duration / 60.0
    amplitudes: list[float] = []
    direction_changes = 0
    movements = 0
    previous_sign = 0
    losses = 0
    for previous, current in zip(samples, samples[1:], strict=False):
        delta = abs(current.actual_pan - previous.actual_pan) + abs(
            current.actual_tilt - previous.actual_tilt
        )
        if delta > 0.25:
            movements += 1
            amplitudes.append(delta)
        sign = 1 if current.pan_velocity > 0.2 else -1 if current.pan_velocity < -0.2 else 0
        if sign and previous_sign and sign != previous_sign:
            direction_changes += 1
        if sign:
            previous_sign = sign
        if previous.tracking_state != "TARGET_LOST" and current.tracking_state == "TARGET_LOST":
            losses += 1
    errors = [abs(s.target_x or 0.0) + abs(s.target_y or 0.0) for s in samples]
    micro_changes = sum(1 for value in amplitudes if value < 0.75)
    return SessionMetrics(
        movements / minutes,
        sum(amplitudes) / len(amplitudes) if amplitudes else 0.0,
        direction_changes / minutes,
        sum(s.in_deadzone for s in samples) / len(samples),
        sum(errors) / (2.0 * len(errors)),
        max(max(abs(s.pan_velocity), abs(s.tilt_velocity)) for s in samples),
        max(max(abs(s.pan_acceleration), abs(s.tilt_acceleration)) for s in samples),
        losses,
        micro_changes / minutes,
    )
