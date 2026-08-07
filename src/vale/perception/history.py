from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import acos, degrees, sqrt

from vale.perception.models import HumanObservation, Landmark


@dataclass(frozen=True, slots=True)
class MotionFeatures:
    velocity_x: float = 0.0
    velocity_y: float = 0.0
    speed: float = 0.0
    scale_rate: float = 0.0
    landmark_speed: float = 0.0
    motion_salience: float = 0.0


class HumanMotionHistory:
    """Bounded temporal geometry buffer; image frames are never stored."""

    def __init__(self, duration_seconds: float = 2.5, maximum_samples: int = 90) -> None:
        self.duration_seconds = max(0.2, duration_seconds)
        self._samples: deque[HumanObservation] = deque(maxlen=max(2, maximum_samples))

    @property
    def samples(self) -> tuple[HumanObservation, ...]:
        return tuple(self._samples)

    def append(self, observation: HumanObservation) -> None:
        self._samples.append(observation)
        cutoff = observation.timestamp - self.duration_seconds
        while self._samples and self._samples[0].timestamp < cutoff:
            self._samples.popleft()

    def clear(self) -> None:
        self._samples.clear()

    def recent(self, seconds: float, now: float | None = None) -> tuple[HumanObservation, ...]:
        if not self._samples:
            return ()
        end = self._samples[-1].timestamp if now is None else now
        cutoff = end - seconds
        return tuple(sample for sample in self._samples if sample.timestamp >= cutoff)

    def features(self) -> MotionFeatures:
        if len(self._samples) < 2:
            return MotionFeatures()
        first = self._samples[0]
        last = self._samples[-1]
        dt = max(0.001, last.timestamp - first.timestamp)
        vx = (last.body_center_x - first.body_center_x) / dt
        vy = (last.body_center_y - first.body_center_y) / dt
        speed = sqrt(vx * vx + vy * vy)
        scale_rate = (last.apparent_scale - first.apparent_scale) / dt
        landmark_speeds: list[float] = []
        for name, point in last.landmarks.items():
            previous = first.landmarks.get(name)
            if previous is None or min(point.confidence, previous.confidence) < 0.35:
                continue
            dx = point.x - previous.x
            dy = point.y - previous.y
            landmark_speeds.append(sqrt(dx * dx + dy * dy) / dt)
        landmark_speed = sum(landmark_speeds) / len(landmark_speeds) if landmark_speeds else 0.0
        salience = min(1.0, speed * 4.0 + landmark_speed * 2.0 + abs(scale_rate) * 2.0)
        return MotionFeatures(vx, vy, speed, scale_rate, landmark_speed, salience)


def joint_angle(first: Landmark | None, vertex: Landmark | None, last: Landmark | None) -> float:
    if first is None or vertex is None or last is None:
        return 180.0
    ax, ay = first.x - vertex.x, first.y - vertex.y
    bx, by = last.x - vertex.x, last.y - vertex.y
    denominator = sqrt(ax * ax + ay * ay) * sqrt(bx * bx + by * by)
    if denominator <= 1e-9:
        return 180.0
    cosine = max(-1.0, min(1.0, (ax * bx + ay * by) / denominator))
    return degrees(acos(cosine))


def direction_changes(values: list[float], epsilon: float = 0.008) -> int:
    changes = 0
    previous_sign = 0
    for previous, current in zip(values, values[1:], strict=False):
        delta = current - previous
        sign = 1 if delta > epsilon else -1 if delta < -epsilon else 0
        if sign and previous_sign and sign != previous_sign:
            changes += 1
        if sign:
            previous_sign = sign
    return changes
