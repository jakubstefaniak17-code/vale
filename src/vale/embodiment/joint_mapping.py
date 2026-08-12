from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from vale.embodiment.motion import TargetPose


class JointAngleDomain(StrEnum):
    """The three angle spaces used by VALE.

    LOGICAL is the application-facing coordinate system, URDF is the official
    Waveshare kinematic coordinate system, and HARDWARE is the JSON/servo
    coordinate system accepted by the RoArm controller.
    """

    LOGICAL = "LOGICAL"
    URDF = "URDF"
    HARDWARE = "HARDWARE"


@dataclass(frozen=True, slots=True)
class JointAngles:
    domain: JointAngleDomain
    radians: TargetPose

    @classmethod
    def from_degrees(cls, domain: JointAngleDomain, values: TargetPose) -> JointAngles:
        j1, j2, j3, j4 = values.values()
        return cls(domain, TargetPose(*(math.radians(v) for v in (j1, j2, j3, j4))))

    def degrees(self) -> TargetPose:
        j1, j2, j3, j4 = self.radians.values()
        return TargetPose(*(math.degrees(v) for v in (j1, j2, j3, j4)))


@dataclass(frozen=True, slots=True)
class JointMapping:
    """Auditable affine maps between logical, URDF and RoArm hardware angles.

    The hardware signs and J4 ``pi - angle`` conversion are taken from the
    official Waveshare ROS2 driver. Logical and URDF angles intentionally
    coincide in v0.9.2 so there is only one kinematic truth in the solver.
    """

    source: str = (
        "https://github.com/waveshareteam/roarm_ws_em0/blob/ros2-humble/"
        "src/roarm_main/roarm_driver/roarm_driver/roarm_driver.py"
    )
    source_revision: str = "f06b2ed6c1ddc5b7690975fdbba84aab626a2229"

    def logical_to_urdf(self, angles: JointAngles) -> JointAngles:
        self._require(angles, JointAngleDomain.LOGICAL)
        return JointAngles(JointAngleDomain.URDF, angles.radians)

    def urdf_to_logical(self, angles: JointAngles) -> JointAngles:
        self._require(angles, JointAngleDomain.URDF)
        return JointAngles(JointAngleDomain.LOGICAL, angles.radians)

    def urdf_to_hardware(self, angles: JointAngles) -> JointAngles:
        self._require(angles, JointAngleDomain.URDF)
        j1, j2, j3, j4 = angles.radians.values()
        return JointAngles(
            JointAngleDomain.HARDWARE,
            TargetPose(-j1, -j2, j3, math.pi - j4),
        )

    def hardware_to_urdf(self, angles: JointAngles) -> JointAngles:
        self._require(angles, JointAngleDomain.HARDWARE)
        base, shoulder, elbow, hand = angles.radians.values()
        return JointAngles(
            JointAngleDomain.URDF,
            TargetPose(-base, -shoulder, elbow, math.pi - hand),
        )

    def logical_to_hardware(self, angles: JointAngles) -> JointAngles:
        return self.urdf_to_hardware(self.logical_to_urdf(angles))

    def hardware_to_logical(self, angles: JointAngles) -> JointAngles:
        return self.urdf_to_logical(self.hardware_to_urdf(angles))

    @staticmethod
    def _require(angles: JointAngles, expected: JointAngleDomain) -> None:
        if angles.domain is not expected:
            raise ValueError(f"Expected {expected.value} angles, got {angles.domain.value}")


DEFAULT_JOINT_MAPPING = JointMapping()
