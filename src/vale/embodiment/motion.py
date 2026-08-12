from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum

JOINT_NAMES = ("j1", "j2", "j3", "j4")


@dataclass(frozen=True, slots=True)
class TargetPose:
    j1: float = 0.0
    j2: float = -8.0
    j3: float = 25.0
    j4: float = 30.0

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


@dataclass(frozen=True, slots=True)
class JointDynamicLimit:
    maximum_velocity_deg_s: float
    maximum_acceleration_deg_s2: float
    maximum_jerk_deg_s3: float


@dataclass(frozen=True, slots=True)
class TrajectorySample:
    position: TargetPose
    velocity: TargetPose
    acceleration: TargetPose
    elapsed_seconds: float
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class PlannedJointTrajectory:
    """Synchronized quintic trajectory with C2-continuous endpoints."""

    start: MotionState
    target: TargetPose
    duration_seconds: float
    coefficients: tuple[tuple[float, float, float, float, float, float], ...]

    def sample(self, elapsed_seconds: float) -> TrajectorySample:
        time_value = min(self.duration_seconds, max(0.0, elapsed_seconds))
        positions: list[float] = []
        velocities: list[float] = []
        accelerations: list[float] = []
        for a0, a1, a2, a3, a4, a5 in self.coefficients:
            positions.append(
                a0
                + a1 * time_value
                + a2 * time_value**2
                + a3 * time_value**3
                + a4 * time_value**4
                + a5 * time_value**5
            )
            velocities.append(
                a1
                + 2 * a2 * time_value
                + 3 * a3 * time_value**2
                + 4 * a4 * time_value**3
                + 5 * a5 * time_value**4
            )
            accelerations.append(
                2 * a2 + 6 * a3 * time_value + 12 * a4 * time_value**2 + 20 * a5 * time_value**3
            )
        if time_value >= self.duration_seconds:
            positions = list(self.target.values())
            velocities = [0.0] * 4
            accelerations = [0.0] * 4
        return TrajectorySample(
            TargetPose.from_values(tuple(positions)),  # type: ignore[arg-type]
            TargetPose.from_values(tuple(velocities)),  # type: ignore[arg-type]
            TargetPose.from_values(tuple(accelerations)),  # type: ignore[arg-type]
            time_value,
            self.duration_seconds,
        )


class JointTrajectoryGenerator:
    """Plans one time-scaled trajectory shared by all four joints."""

    def plan(
        self,
        state: MotionState,
        target: TargetPose,
        style: MotionStyleProfile,
        limits: tuple[JointDynamicLimit, ...] | None = None,
    ) -> PlannedJointTrajectory:
        dynamic_limits = limits or tuple(
            JointDynamicLimit(
                style.maximum_velocity_deg_s,
                style.maximum_acceleration_deg_s2,
                style.maximum_jerk_deg_s3,
            )
            for _ in JOINT_NAMES
        )
        durations = []
        for start, end, velocity, limit in zip(
            state.position.values(),
            target.values(),
            state.velocity.values(),
            dynamic_limits,
            strict=True,
        ):
            distance = abs(end - start)
            durations.append(
                max(
                    0.3,
                    1.2 * 1.875 * distance / max(1e-6, limit.maximum_velocity_deg_s),
                    1.2
                    * math.sqrt(5.774 * distance / max(1e-6, limit.maximum_acceleration_deg_s2)),
                    1.2 * (60 * distance / max(1e-6, limit.maximum_jerk_deg_s3)) ** (1 / 3),
                    1.2 * abs(velocity) / max(1e-6, limit.maximum_acceleration_deg_s2),
                )
            )
        duration = max(durations)
        coefficients = tuple(
            _quintic_coefficients(start, velocity, acceleration, end, duration)
            for start, velocity, acceleration, end in zip(
                state.position.values(),
                state.velocity.values(),
                state.acceleration.values(),
                target.values(),
                strict=True,
            )
        )
        return PlannedJointTrajectory(state, target, duration, coefficients)


@dataclass(frozen=True, slots=True)
class AttentionOutput:
    eyes_x: float
    eyes_y: float
    display_x: float
    display_y: float
    arm_x: float
    level: int


class AttentionCascade:
    """Filtered eyes-first -> display -> arm response with hold and hysteresis."""

    def __init__(self, deadzone: float = 0.06) -> None:
        self.deadzone = deadzone
        self._x = 0.0
        self._y = 0.0
        self._held_seconds = 0.0
        self._level = 1

    def update(
        self, target_x: float, target_y: float, confidence: float, delta_seconds: float
    ) -> AttentionOutput:
        dt = max(0.0, min(0.25, delta_seconds))
        if confidence < 0.45:
            target_x = target_y = 0.0
        alpha = 1.0 - math.exp(-dt * 7.0)
        previous_x = self._x
        self._x += (target_x - self._x) * alpha
        self._y += (target_y - self._y) * alpha
        displacement = max(abs(self._x), abs(self._y))
        stable = abs(self._x - previous_x) < 0.025
        self._held_seconds = self._held_seconds + dt if stable else 0.0
        if displacement < self.deadzone:
            self._level = 1
        elif displacement > 0.56 and self._held_seconds >= 0.65:
            self._level = 3
        elif displacement > 0.2 and self._held_seconds >= 0.22:
            self._level = max(self._level, 2)
        elif displacement < 0.15:
            self._level = 1
        eyes_x = 0.0 if displacement < self.deadzone else self._x
        eyes_y = 0.0 if displacement < self.deadzone else self._y
        display_scale = 1.0 if self._level >= 2 else 0.0
        arm_scale = 1.0 if self._level >= 3 else 0.0
        return AttentionOutput(
            eyes_x,
            eyes_y,
            self._x * display_scale,
            self._y * display_scale,
            self._x * arm_scale,
            self._level,
        )


def compose_target(base: TargetPose, layers: tuple[MotionLayer, ...]) -> TargetPose:
    values = list(base.values())
    for layer in sorted(layers, key=lambda item: item.priority):
        if not layer.enabled or layer.weight <= 0:
            continue
        for index, offset in enumerate(layer.offset.values()):
            values[index] += offset * min(1.0, layer.weight)
    return TargetPose.from_values(tuple(values))  # type: ignore[arg-type]


class MotionEngine:
    """One synchronized delta-time trajectory for simulation and future hardware."""

    def __init__(self, initial: TargetPose | None = None) -> None:
        pose = initial or TargetPose()
        self.state = MotionState(target=pose, position=pose)
        self._accumulator = 0.0
        self._generator = JointTrajectoryGenerator()
        self._trajectory: PlannedJointTrajectory | None = None
        self._trajectory_elapsed = 0.0
        self._style: MotionStyleProfile | None = None

    def reset(self, pose: TargetPose | None = None) -> MotionState:
        value = pose or TargetPose()
        self.state = MotionState(target=value, position=value)
        self._accumulator = 0.0
        self._trajectory = None
        self._trajectory_elapsed = 0.0
        self._style = None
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
        if (
            self._trajectory is None
            or max(
                abs(left - right)
                for left, right in zip(
                    self._trajectory.target.values(), target.values(), strict=True
                )
            )
            > 0.025
            or self._style != style
        ):
            self._trajectory = self._generator.plan(self.state, target, style)
            self._trajectory_elapsed = 0.0
            self._style = style
        sample = self._trajectory.sample(self._trajectory_elapsed)
        while self._accumulator + 1e-12 >= fixed_step:
            self._accumulator -= fixed_step
            self._trajectory_elapsed += fixed_step
            sample = self._trajectory.sample(self._trajectory_elapsed)
        settled = self._trajectory_elapsed >= self._trajectory.duration_seconds
        self.state = MotionState(
            target=target,
            position=sample.position,
            velocity=sample.velocity,
            acceleration=sample.acceleration,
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


def _quintic_coefficients(
    start: float,
    start_velocity: float,
    start_acceleration: float,
    target: float,
    duration: float,
) -> tuple[float, float, float, float, float, float]:
    t = max(1e-6, duration)
    delta = target - start
    a0 = start
    a1 = start_velocity
    a2 = start_acceleration / 2.0
    a3 = (20 * delta - 12 * start_velocity * t - 3 * start_acceleration * t * t) / (2 * t**3)
    a4 = (-30 * delta + 16 * start_velocity * t + 3 * start_acceleration * t * t) / (2 * t**4)
    a5 = (12 * delta - 6 * start_velocity * t - start_acceleration * t * t) / (2 * t**5)
    return a0, a1, a2, a3, a4, a5
