from __future__ import annotations

from dataclasses import dataclass
from math import atan2, hypot

from vale.perception.history import direction_changes, joint_angle
from vale.perception.models import HumanObservation, Landmark


@dataclass(frozen=True, slots=True)
class TemporalFeatures:
    timestamp: float
    duration: float
    sample_count: int
    pose_confidence: float
    normalized_joints: tuple[float, ...]
    centroid_velocity_x: float
    centroid_velocity_y: float
    centroid_speed: float
    body_scale_rate: float
    wrist_velocity_left: float
    wrist_velocity_right: float
    elbow_velocity_left: float
    elbow_velocity_right: float
    hip_velocity: float
    shoulder_orientation: float
    knee_angle_left: float
    knee_angle_right: float
    elbow_angle_left: float
    elbow_angle_right: float
    wrist_to_head_left: float
    wrist_to_head_right: float
    wrist_to_mouth_left: float
    wrist_to_mouth_right: float
    hand_distance: float
    symmetry: float
    motion_energy: float
    wrist_periodicity_left: int
    wrist_periodicity_right: int


class TemporalFeatureExtractor:
    """Extracts translation/scale-resistant features from a bounded skeleton sequence."""

    _JOINTS = (
        "nose",
        "left_shoulder",
        "right_shoulder",
        "left_elbow",
        "right_elbow",
        "left_wrist",
        "right_wrist",
        "left_hip",
        "right_hip",
        "left_knee",
        "right_knee",
        "left_ankle",
        "right_ankle",
    )

    def extract(self, samples: tuple[HumanObservation, ...]) -> TemporalFeatures:
        if not samples:
            return TemporalFeatures(
                0.0,
                0.0,
                0,
                0.0,
                (),
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
                180.0,
                180.0,
                180.0,
                180.0,
                1.0,
                1.0,
                1.0,
                1.0,
                1.0,
                0.0,
                0.0,
                0,
                0,
            )
        first, last = samples[0], samples[-1]
        duration = max(0.001, last.timestamp - first.timestamp)
        scale = max(0.08, last.apparent_scale)
        torso = last.torso_center
        center_x = last.body_center_x if torso is None else torso.x
        center_y = last.body_center_y if torso is None else torso.y
        shoulder_orientation = self._orientation(last, "left_shoulder", "right_shoulder")
        normalized: list[float] = []
        cosine, sine = self._rotation(-shoulder_orientation)
        for name in self._JOINTS:
            point = last.point(name)
            if point is None:
                normalized.extend((0.0, 0.0, 0.0))
                continue
            dx, dy = (point.x - center_x) / scale, (point.y - center_y) / scale
            normalized.extend((dx * cosine - dy * sine, dx * sine + dy * cosine, point.confidence))
        vx = (last.body_center_x - first.body_center_x) / duration
        vy = (last.body_center_y - first.body_center_y) / duration
        left_wrist_x = [p.x for sample in samples if (p := sample.point("left_wrist")) is not None]
        right_wrist_x = [
            p.x for sample in samples if (p := sample.point("right_wrist")) is not None
        ]
        head = last.head_center
        mouth = self._mouth(last)
        left_wrist, right_wrist = last.point("left_wrist"), last.point("right_wrist")
        left_speed = self._point_speed(first, last, "left_wrist", duration, scale)
        right_speed = self._point_speed(first, last, "right_wrist", duration, scale)
        energies = [self._point_speed(first, last, name, duration, scale) for name in self._JOINTS]
        return TemporalFeatures(
            last.timestamp,
            duration,
            len(samples),
            sum(sample.confidence for sample in samples) / len(samples),
            tuple(normalized),
            vx / scale,
            vy / scale,
            hypot(vx, vy) / scale,
            (last.apparent_scale - first.apparent_scale) / duration,
            left_speed,
            right_speed,
            self._point_speed(first, last, "left_elbow", duration, scale),
            self._point_speed(first, last, "right_elbow", duration, scale),
            (
                self._point_speed(first, last, "left_hip", duration, scale)
                + self._point_speed(first, last, "right_hip", duration, scale)
            )
            / 2.0,
            shoulder_orientation,
            joint_angle(last.point("left_hip"), last.point("left_knee"), last.point("left_ankle")),
            joint_angle(
                last.point("right_hip"), last.point("right_knee"), last.point("right_ankle")
            ),
            joint_angle(last.point("left_shoulder"), last.point("left_elbow"), left_wrist),
            joint_angle(last.point("right_shoulder"), last.point("right_elbow"), right_wrist),
            self._relative_distance(left_wrist, head, scale),
            self._relative_distance(right_wrist, head, scale),
            self._relative_distance(left_wrist, mouth, scale),
            self._relative_distance(right_wrist, mouth, scale),
            self._relative_distance(left_wrist, right_wrist, scale),
            max(0.0, 1.0 - abs(left_speed - right_speed)),
            sum(energies) / len(energies),
            direction_changes(left_wrist_x, 0.012),
            direction_changes(right_wrist_x, 0.012),
        )

    @staticmethod
    def _point_speed(
        first: HumanObservation, last: HumanObservation, name: str, duration: float, scale: float
    ) -> float:
        a, b = first.point(name), last.point(name)
        if a is None or b is None:
            return 0.0
        return hypot(b.x - a.x, b.y - a.y) / duration / scale

    @staticmethod
    def _relative_distance(a: Landmark | None, b: Landmark | None, scale: float) -> float:
        if a is None or b is None:
            return 1.0
        return hypot(a.x - b.x, a.y - b.y) / scale

    @staticmethod
    def _orientation(observation: HumanObservation, left: str, right: str) -> float:
        a, b = observation.point(left), observation.point(right)
        return 0.0 if a is None or b is None else atan2(b.y - a.y, b.x - a.x)

    @staticmethod
    def _rotation(angle: float) -> tuple[float, float]:
        from math import cos, sin

        return cos(angle), sin(angle)

    @staticmethod
    def _mouth(observation: HumanObservation) -> Landmark | None:
        nose = observation.point("nose")
        if nose is None:
            return observation.head_center
        return Landmark(
            nose.x,
            nose.y + observation.apparent_scale * 0.035,
            nose.z,
            nose.visibility,
            nose.presence,
        )
