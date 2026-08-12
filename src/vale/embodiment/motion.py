from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

JOINT_NAMES = ("j1", "j2", "j3", "j4")


@dataclass(frozen=True, slots=True)
class TargetPose:
    j1: float = 0.0
    j2: float = -11.0
    j3: float = 22.0
    j4: float = 8.0

    def values(self) -> tuple[float, float, float, float]:
        return self.j1, self.j2, self.j3, self.j4

    @classmethod
    def from_values(cls, values: tuple[float, float, float, float]) -> TargetPose:
        return cls(*values)


@dataclass(frozen=True, slots=True)
class MotionLayer:
    name: str
    offset: TargetPose = field(default_factory=lambda: TargetPose(0.0, 0.0, 0.0, 0.0))
    weight: float = 1.0
    priority: int = 0
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class TrajectoryKeyframe:
    time_seconds: float
    pose: TargetPose


@dataclass(frozen=True, slots=True)
class MotionTrajectory:
    name: str
    keyframes: tuple[TrajectoryKeyframe, ...]
    loop: bool = False

    def sample(self, time_seconds: float) -> TargetPose:
        if not self.keyframes:
            return TargetPose()
        duration = self.keyframes[-1].time_seconds
        if self.loop and duration > 0:
            time_seconds %= duration
        if time_seconds <= self.keyframes[0].time_seconds:
            return self.keyframes[0].pose
        for left, right in zip(self.keyframes, self.keyframes[1:], strict=False):
            if time_seconds <= right.time_seconds:
                span = max(1e-6, right.time_seconds - left.time_seconds)
                alpha = (time_seconds - left.time_seconds) / span
                return TargetPose.from_values(
                    tuple(
                        a + (b - a) * alpha
                        for a, b in zip(left.pose.values(), right.pose.values(), strict=True)
                    )  # type: ignore[arg-type]
                )
        return self.keyframes[-1].pose


class MotionStyleName(StrEnum):
    STILL = "STILL"
    CALM = "CALM"
    ATTENTIVE = "ATTENTIVE"
    PLAYFUL = "PLAYFUL"
    CAUTIOUS = "CAUTIOUS"


@dataclass(frozen=True, slots=True)
class MotionStyleProfile:
    frequency_hz: float
    maximum_velocity_deg_s: float
    maximum_acceleration_deg_s2: float
    maximum_jerk_deg_s3: float
    settle_error_deg: float = 0.08
    settle_velocity_deg_s: float = 0.12

    @classmethod
    def named(cls, name: str | MotionStyleName) -> MotionStyleProfile:
        return {
            MotionStyleName.STILL: cls(1.15, 38.0, 105.0, 520.0),
            MotionStyleName.CALM: cls(1.55, 52.0, 150.0, 720.0),
            MotionStyleName.ATTENTIVE: cls(2.05, 72.0, 220.0, 1050.0),
            MotionStyleName.PLAYFUL: cls(2.45, 88.0, 280.0, 1350.0),
            MotionStyleName.CAUTIOUS: cls(1.0, 30.0, 80.0, 360.0),
        }[MotionStyleName(str(name))]


@dataclass(frozen=True, slots=True)
class MotionState:
    target: TargetPose = field(default_factory=TargetPose)
    position: TargetPose = field(default_factory=TargetPose)
    velocity: TargetPose = field(default_factory=lambda: TargetPose(0.0, 0.0, 0.0, 0.0))
    acceleration: TargetPose = field(default_factory=lambda: TargetPose(0.0, 0.0, 0.0, 0.0))
    elapsed_seconds: float = 0.0
    settled: bool = True


def compose_target(base: TargetPose, layers: tuple[MotionLayer, ...]) -> TargetPose:
    values = list(base.values())
    for layer in sorted(layers, key=lambda item: item.priority):
        if not layer.enabled or layer.weight <= 0:
            continue
        for index, offset in enumerate(layer.offset.values()):
            values[index] += offset * min(1.0, layer.weight)
    return TargetPose.from_values(tuple(values))  # type: ignore[arg-type]


class MotionEngine:
    """One delta-time motion path for semantic pose, gaze and bounded gesture layers."""

    def __init__(self, initial: TargetPose | None = None) -> None:
        pose = initial or TargetPose()
        self.state = MotionState(target=pose, position=pose)
        self._accumulator = 0.0

    def reset(self, pose: TargetPose | None = None) -> MotionState:
        value = pose or TargetPose()
        self.state = MotionState(target=value, position=value)
        self._accumulator = 0.0
        return self.state

    def step(
        self,
        target: TargetPose,
        delta_seconds: float,
        style: MotionStyleProfile,
        layers: tuple[MotionLayer, ...] = (),
    ) -> MotionState:
        target = compose_target(target, layers)
        elapsed = max(0.0, min(0.25, float(delta_seconds)))
        self._accumulator += elapsed
        fixed_step = 1.0 / 240.0
        if self._accumulator < fixed_step:
            return self.state
        position = list(self.state.position.values())
        velocity = list(self.state.velocity.values())
        acceleration = list(self.state.acceleration.values())
        omega = 2.0 * 3.141592653589793 * style.frequency_hz
        while self._accumulator + 1e-12 >= fixed_step:
            dt = fixed_step
            self._accumulator -= fixed_step
            for index, desired in enumerate(target.values()):
                error = desired - position[index]
                stopping_velocity = (2.0 * style.maximum_acceleration_deg_s2 * abs(error)) ** 0.5
                desired_velocity = _signed(
                    min(
                        style.maximum_velocity_deg_s,
                        omega * abs(error),
                        stopping_velocity,
                    ),
                    error,
                )
                requested_acceleration = _clamp(
                    (desired_velocity - velocity[index]) * omega,
                    -style.maximum_acceleration_deg_s2,
                    style.maximum_acceleration_deg_s2,
                )
                jerk = _clamp(
                    (requested_acceleration - acceleration[index]) / dt,
                    -style.maximum_jerk_deg_s3,
                    style.maximum_jerk_deg_s3,
                )
                acceleration[index] = _clamp(
                    acceleration[index] + jerk * dt,
                    -style.maximum_acceleration_deg_s2,
                    style.maximum_acceleration_deg_s2,
                )
                velocity[index] = _clamp(
                    velocity[index] + acceleration[index] * dt,
                    -style.maximum_velocity_deg_s,
                    style.maximum_velocity_deg_s,
                )
                next_position = position[index] + velocity[index] * dt
                if error * (desired - next_position) < 0.0 and abs(desired - next_position) < 0.3:
                    next_position = desired
                    velocity[index] = 0.0
                    acceleration[index] = 0.0
                position[index] = next_position
        errors = [abs(a - b) for a, b in zip(position, target.values(), strict=True)]
        settled = (
            max(errors) <= style.settle_error_deg
            and max(map(abs, velocity)) <= style.settle_velocity_deg_s
        )
        if settled:
            position = list(target.values())
            velocity = [0.0] * 4
            acceleration = [0.0] * 4
        self.state = MotionState(
            target=target,
            position=TargetPose.from_values(tuple(position)),  # type: ignore[arg-type]
            velocity=TargetPose.from_values(tuple(velocity)),  # type: ignore[arg-type]
            acceleration=TargetPose.from_values(tuple(acceleration)),  # type: ignore[arg-type]
            elapsed_seconds=self.state.elapsed_seconds + elapsed,
            settled=settled,
        )
        return self.state


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return min(maximum, max(minimum, value))


def _signed(magnitude: float, sign_source: float) -> float:
    if sign_source == 0.0:
        return 0.0
    return magnitude if sign_source > 0.0 else -magnitude
