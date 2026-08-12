from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from vale.embodiment.geometry import (
    ArmGeometry,
    Matrix3,
    Matrix4,
    Vector3,
    _identity,
    _multiply,
    default_robot_description,
)
from vale.embodiment.motion import TargetPose

MECHANICAL_HOME = TargetPose(0.0, 0.0, 90.0, 0.0)


@dataclass(frozen=True, slots=True)
class AttentionTarget:
    position_m: Vector3 = (0.215617187, -0.95, 0.568180191)
    frame: str = "BASE"
    source: str = "SYNTHETIC"
    confidence: float = 1.0
    label: str = "CENTER"

    @classmethod
    def preset(cls, name: str) -> AttentionTarget:
        key = name.strip().upper()
        center = (0.215617187, -0.95, 0.568180191)
        presets: dict[str, Vector3] = {
            "CENTER": center,
            "LEFT_15": (-0.028933, -0.95, center[2]),
            "LEFT_30": (-0.259933, -0.95, center[2]),
            "RIGHT_15": (0.460167, -0.95, center[2]),
            "RIGHT_30": (0.691167, -0.95, center[2]),
            "UP_15": (center[0], -0.95, 0.812680),
            "DOWN_15": (center[0], -0.95, 0.323680),
            "UP_LEFT": (-0.028933, -0.95, 0.812680),
            "UP_RIGHT": (0.460167, -0.95, 0.812680),
            "DOWN_LEFT": (-0.028933, -0.95, 0.323680),
            "DOWN_RIGHT": (0.460167, -0.95, 0.323680),
            "NEAR": (center[0], -0.55, center[2]),
            "FAR": (center[0], -1.45, center[2]),
        }
        if key not in presets:
            raise ValueError(f"Unknown attention target preset: {name}")
        return cls(presets[key], label=key)


@dataclass(frozen=True, slots=True)
class MotionIntent:
    """Thin boundary between future behavior and mechanical motion."""

    target: AttentionTarget
    mode: str = "ATTEND"
    urgency: float = 0.4
    motion_scale: float = 0.7

    def __post_init__(self) -> None:
        if not 0.0 <= self.urgency <= 1.0:
            raise ValueError("urgency must be in range 0..1")
        if not 0.0 < self.motion_scale <= 1.0:
            raise ValueError("motion_scale must be in range (0, 1]")


@dataclass(frozen=True, slots=True)
class HeadPose:
    position_m: Vector3
    forward: Vector3
    up: Vector3
    mount_transform: Matrix4
    face_transform: Matrix4


@dataclass(frozen=True, slots=True)
class NeutralHeadDefinition:
    position_m: Vector3 = (0.215617187, -0.063166830, 0.568180191)
    forward: Vector3 = (0.0, -1.0, 0.0)
    up: Vector3 = (0.0, 0.0, 1.0)
    source: str = "VALE_HEAD_V01 desired product pose; not a joint-space constant"


@dataclass(frozen=True, slots=True)
class SolverWeights:
    gaze: float = 35.0
    upright: float = 1.5
    position: float = 65.0
    movement: float = 0.08
    neutral: float = 0.05
    limits: float = 0.12
    wrist: float = 0.10


@dataclass(frozen=True, slots=True)
class HeadPoseSolution:
    logical_angles_deg: TargetPose
    head_pose: HeadPose
    target: AttentionTarget
    desired_position_m: Vector3
    position_error_m: float
    target_alignment_error_deg: float
    upright_error_deg: float
    cost: float
    cost_terms: dict[str, float]
    minimum_limit_margin_deg: float
    converged: bool
    why: str

    def to_dict(self) -> dict[str, object]:
        value = asdict(self)
        value["logical_angles_deg"] = {
            key: val
            for key, val in zip(
                ("j1", "j2", "j3", "j4"),
                self.logical_angles_deg.values(),
                strict=True,
            )
        }
        return value


class HeadKinematics:
    """BASE -> J1 -> J2 -> J3 -> J4 -> DISPLAY_MOUNT -> DISPLAY_FACE."""

    def __init__(self, geometry: ArmGeometry | None = None) -> None:
        self.geometry = geometry or ArmGeometry()
        self.description = default_robot_description()

    def forward(self, logical_angles_deg: TargetPose) -> HeadPose:
        joint_values = {
            joint.name: math.radians(value)
            for joint, value in zip(
                self.description.joints, logical_angles_deg.values(), strict=True
            )
        }
        j4 = self.description.forward_kinematics(joint_values)["vale_display_mount"]
        head = self.geometry.head
        j4_to_mount = _matrix_transform(
            _millimetres_to_metres(head.j4_to_mount_offset_mm),
            head.j4_to_mount_rotation,
        )
        mount = _multiply(j4, j4_to_mount)
        mount_to_face = _matrix_transform(
            _millimetres_to_metres(head.mount_to_face_offset_mm),
            _matrix3_identity(),
        )
        face = _multiply(mount, mount_to_face)
        return HeadPose(
            position_m=_translation(face),
            forward=_normalize(_apply_vector(face, head.face_forward_axis)),
            up=_normalize(_apply_vector(face, head.face_up_axis)),
            mount_transform=mount,
            face_transform=face,
        )

    def frame_transforms(
        self, logical_angles_deg: TargetPose, target: AttentionTarget | None = None
    ) -> dict[str, Matrix4]:
        joint_values = {
            joint.name: math.radians(value)
            for joint, value in zip(
                self.description.joints, logical_angles_deg.values(), strict=True
            )
        }
        transforms = self.description.forward_kinematics(joint_values)
        head = self.forward(logical_angles_deg)
        camera = _matrix_transform(
            _millimetres_to_metres(self.geometry.camera_position_mm),
            ((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)),
        )
        frames = {
            "WORLD": _identity(),
            "BASE": _identity(),
            "CAMERA": camera,
            "J1": transforms["link1"],
            "J2": transforms["link2"],
            "J3": transforms["link3"],
            "J4": transforms["vale_display_mount"],
            "DISPLAY_MOUNT": head.mount_transform,
            "DISPLAY_FACE": head.face_transform,
        }
        if target is not None:
            frames["ATTENTION_TARGET"] = _matrix_transform(
                target.position_m, _matrix3_identity()
            )
        return frames


class CameraAttentionProjector:
    """Turns a tracked face in CAMERA into an AttentionTarget in BASE."""

    def __init__(self, geometry: ArmGeometry | None = None) -> None:
        self.geometry = geometry or ArmGeometry()

    def project(
        self,
        normalized_x: float,
        normalized_y: float,
        *,
        depth_m: float = 0.85,
        confidence: float = 1.0,
    ) -> AttentionTarget:
        x = max(-1.0, min(1.0, normalized_x))
        y = max(-1.0, min(1.0, normalized_y))
        depth = max(0.35, min(2.0, depth_m))
        horizontal = math.tan(math.radians(self.geometry.camera_fov_deg) / 2.0) * x
        vertical = math.tan(math.radians(self.geometry.camera_vertical_fov_deg) / 2.0) * -y
        ray = _normalize((horizontal, -1.0, vertical))
        camera = tuple(value / 1000.0 for value in self.geometry.camera_position_mm)
        return AttentionTarget(
            tuple(camera[index] + depth * ray[index] for index in range(3)),  # type: ignore[arg-type]
            source="FACE_TRACK",
            confidence=max(0.0, min(1.0, confidence)),
            label="TRACKED_FACE",
        )


class HeadPoseSolver:
    """Deterministic constrained 4-DOF solver optimized for display attention."""

    def __init__(
        self,
        kinematics: HeadKinematics | None = None,
        weights: SolverWeights | None = None,
    ) -> None:
        self.kinematics = kinematics or HeadKinematics()
        self.weights = weights or SolverWeights()
        self.neutral_head = NeutralHeadDefinition()
        self._limits = tuple(
            (joint.minimum_deg, joint.maximum_deg)
            for joint in self.kinematics.geometry.joints
        )
        self._preferred_neutral = TargetPose(0.0, -8.0, 25.0, 0.0)

    @property
    def mechanical_home(self) -> TargetPose:
        return MECHANICAL_HOME

    def solve_neutral(self, current: TargetPose | None = None) -> HeadPoseSolution:
        target = AttentionTarget(
            (
                self.neutral_head.position_m[0],
                self.neutral_head.position_m[1] - 0.9,
                self.neutral_head.position_m[2],
            ),
            label="VALE_NEUTRAL",
        )
        return self.solve(
            target,
            current=current or MECHANICAL_HOME,
            desired_position_m=self.neutral_head.position_m,
            preferred_neutral=MECHANICAL_HOME,
        )

    def solve(
        self,
        target: AttentionTarget,
        *,
        current: TargetPose | None = None,
        desired_position_m: Vector3 | None = None,
        preferred_neutral: TargetPose | None = None,
    ) -> HeadPoseSolution:
        current_pose = current or self._preferred_neutral
        neutral = preferred_neutral or self._preferred_neutral
        desired = desired_position_m or self._desired_position(target)
        seeds = self._seeds(current_pose, neutral, target)
        best_pose = seeds[0]
        best_cost, best_terms = self._cost(best_pose, target, desired, current_pose, neutral)
        for seed in seeds:
            pose = seed
            cost, terms = self._cost(pose, target, desired, current_pose, neutral)
            for step in (28.0, 14.0, 7.0, 3.0, 1.2, 0.4):
                improved = True
                passes = 0
                while improved and passes < 3:
                    improved = False
                    passes += 1
                    values = list(pose.values())
                    for index in range(4):
                        local_best = cost
                        local_pose = pose
                        local_terms = terms
                        for step_direction in (-1.0, 1.0):
                            candidate_values = values.copy()
                            candidate_values[index] = self._clamp_joint(
                                index, candidate_values[index] + step_direction * step
                            )
                            candidate = TargetPose(*candidate_values)
                            candidate_cost, candidate_terms = self._cost(
                                candidate, target, desired, current_pose, neutral
                            )
                            if candidate_cost + 1e-10 < local_best:
                                local_best = candidate_cost
                                local_pose = candidate
                                local_terms = candidate_terms
                        if local_pose != pose:
                            pose, cost, terms = local_pose, local_best, local_terms
                            values = list(pose.values())
                            improved = True
            if cost < best_cost:
                best_pose, best_cost, best_terms = pose, cost, terms
        head = self.kinematics.forward(best_pose)
        target_direction = _normalize(_subtract(target.position_m, head.position_m))
        alignment = math.degrees(_angle(head.forward, target_direction))
        upright = math.degrees(_angle(head.up, self.neutral_head.up))
        position_error = _length(_subtract(head.position_m, desired))
        margin = min(
            min(value - minimum, maximum - value)
            for value, (minimum, maximum) in zip(
                best_pose.values(), self._limits, strict=True
            )
        )
        converged = alignment <= 4.0 and position_error <= 0.12
        return HeadPoseSolution(
            best_pose,
            head,
            target,
            desired,
            position_error,
            alignment,
            upright,
            best_cost,
            best_terms,
            margin,
            converged,
            (
                "Display orientation prioritized; arm posture balanced against motion, neutral, "
                "joint-limit and wrist-load costs."
            ),
        )

    def _desired_position(self, target: AttentionTarget) -> Vector3:
        neutral = self.neutral_head.position_m
        target_delta = _subtract(target.position_m, neutral)
        ray = _normalize(target_delta)
        distance_shift = max(-0.03, min(0.03, (_length(target_delta) - 0.887) * 0.05))
        return (
            neutral[0] + 0.055 * ray[0],
            neutral[1] + 0.018 * (ray[1] + 1.0) - distance_shift,
            neutral[2] + 0.045 * ray[2],
        )

    def _seeds(
        self, current: TargetPose, neutral: TargetPose, target: AttentionTarget
    ) -> tuple[TargetPose, ...]:
        neutral_head = self.neutral_head.position_m
        target_ray = _subtract(target.position_m, neutral_head)
        yaw_hint = math.degrees(math.atan2(target_ray[0], max(0.05, -target_ray[1])))
        candidates = (
            current,
            neutral,
            MECHANICAL_HOME,
            TargetPose(yaw_hint, -8.0, 25.0, 0.0),
            TargetPose(yaw_hint, -25.0, 55.0, 25.0),
            TargetPose(yaw_hint, 12.0, 65.0, 45.0),
            TargetPose(yaw_hint - 45.0, -20.0, 45.0, 25.0),
            TargetPose(yaw_hint + 45.0, -20.0, 45.0, 25.0),
        )
        return tuple(self._clamp_pose(pose) for pose in candidates)

    def _cost(
        self,
        pose: TargetPose,
        target: AttentionTarget,
        desired: Vector3,
        current: TargetPose,
        neutral: TargetPose,
    ) -> tuple[float, dict[str, float]]:
        head = self.kinematics.forward(pose)
        direction = _normalize(_subtract(target.position_m, head.position_m))
        alignment = _angle(head.forward, direction)
        upright = _angle(head.up, self.neutral_head.up)
        position = _length(_subtract(head.position_m, desired))
        spans = tuple(maximum - minimum for minimum, maximum in self._limits)
        movement = sum(
            ((value - start) / span) ** 2
            for value, start, span in zip(pose.values(), current.values(), spans, strict=True)
        )
        neutral_bias = sum(
            ((value - center) / span) ** 2
            for value, center, span in zip(pose.values(), neutral.values(), spans, strict=True)
        )
        limit_penalty = 0.0
        for value, (minimum, maximum), span in zip(
            pose.values(), self._limits, spans, strict=True
        ):
            normalized_margin = min(value - minimum, maximum - value) / span
            limit_penalty += max(0.0, 0.12 - normalized_margin) ** 2
        wrist_midpoint = sum(self._limits[3]) / 2.0
        wrist = ((pose.j4 - wrist_midpoint) / spans[3]) ** 2
        terms = {
            "gaze": self.weights.gaze * alignment**2,
            "upright": self.weights.upright * upright**2,
            "position": self.weights.position * position**2,
            "movement": self.weights.movement * movement,
            "neutral": self.weights.neutral * neutral_bias,
            "limits": self.weights.limits * limit_penalty,
            "wrist": self.weights.wrist * wrist,
        }
        return sum(terms.values()), terms

    def _clamp_pose(self, pose: TargetPose) -> TargetPose:
        values = pose.values()
        return TargetPose(*(self._clamp_joint(index, values[index]) for index in range(4)))

    def _clamp_joint(self, index: int, value: float) -> float:
        minimum, maximum = self._limits[index]
        return min(maximum, max(minimum, value))


def _matrix3_identity() -> Matrix3:
    return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _millimetres_to_metres(vector: Vector3) -> Vector3:
    return vector[0] / 1000.0, vector[1] / 1000.0, vector[2] / 1000.0


def _matrix_transform(position: Vector3, rotation: Matrix3) -> Matrix4:
    return (
        (rotation[0][0], rotation[0][1], rotation[0][2], position[0]),
        (rotation[1][0], rotation[1][1], rotation[1][2], position[1]),
        (rotation[2][0], rotation[2][1], rotation[2][2], position[2]),
        (0.0, 0.0, 0.0, 1.0),
    )


def _translation(transform: Matrix4) -> Vector3:
    return transform[0][3], transform[1][3], transform[2][3]


def _apply_vector(transform: Matrix4, vector: Vector3) -> Vector3:
    return tuple(
        sum(transform[row][column] * vector[column] for column in range(3))
        for row in range(3)
    )  # type: ignore[return-value]


def _subtract(left: Vector3, right: Vector3) -> Vector3:
    return tuple(a - b for a, b in zip(left, right, strict=True))  # type: ignore[return-value]


def _length(vector: Vector3) -> float:
    return math.sqrt(sum(value * value for value in vector))


def _normalize(vector: Vector3) -> Vector3:
    length = _length(vector)
    if length <= 1e-12:
        return 0.0, -1.0, 0.0
    return tuple(value / length for value in vector)  # type: ignore[return-value]


def _angle(left: Vector3, right: Vector3) -> float:
    dot = sum(a * b for a, b in zip(_normalize(left), _normalize(right), strict=True))
    return math.acos(max(-1.0, min(1.0, dot)))
