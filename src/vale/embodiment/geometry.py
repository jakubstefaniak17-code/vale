from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

WAVESHARE_URDF_SOURCE = (
    "https://github.com/waveshareteam/roarm_ws/blob/main/src/roarm_main/"
    "roarm_description/urdf/roarm_m2/roarm_m2.xacro"
)


@dataclass(frozen=True, slots=True)
class JointGeometry:
    name: str
    origin_mm: tuple[float, float, float]
    axis: tuple[float, float, float]
    minimum_deg: float
    maximum_deg: float


@dataclass(frozen=True, slots=True)
class DisplayHardwareProfile:
    """The target face display. Physical mount dimensions remain an explicit VALE assumption."""

    model: str = "DFRobot DFR1262"
    diagonal_inches: float = 6.67
    width_px: int = 2400
    height_px: int = 1080
    mount_width_mm: float = 167.0
    mount_height_mm: float = 82.0
    mount_depth_mm: float = 12.0
    camera_offset_mm: tuple[float, float, float] = (0.0, -8.0, 16.0)
    source: str = "https://www.dfrobot.com/product-3113.html"
    approximation_note: str = (
        "Mount envelope and camera offset are VALE design assumptions pending the final CAD."
    )

    @property
    def aspect_ratio(self) -> float:
        return self.width_px / self.height_px


@dataclass(frozen=True, slots=True)
class ArmGeometry:
    """RoArm-M2-S kinematic dimensions in millimetres, adapted for VALE's screen head."""

    model: str = "Waveshare RoArm-M2-S"
    source: str = WAVESHARE_URDF_SOURCE
    base_height_mm: float = 123.059270461044
    shoulder_offset_mm: tuple[float, float, float] = (10.0000008759151, 0.0, 123.059270461044)
    upper_arm_vector_mm: tuple[float, float, float] = (236.815132922094, 30.0023995170449, 0.0)
    forearm_vector_mm: tuple[float, float, float] = (2.906, -215.99, -0.66683)
    original_tcp_vector_mm: tuple[float, float, float] = (2.0, -280.2, 0.0)
    display_mount_offset_mm: tuple[float, float, float] = (0.0, -56.0, 0.0)
    joints: tuple[JointGeometry, ...] = field(
        default_factory=lambda: (
            JointGeometry(
                "J1_BASE", (10.0000008759151, 0.0, 123.059270461044), (0, 0, 1), -180, 180
            ),
            JointGeometry(
                "J2_SHOULDER", (10.0000008759151, 0.0, 123.059270461044), (0, 1, 0), -90, 90
            ),
            JointGeometry(
                "J3_ELBOW", (236.815132922094, 30.0023995170449, 0.0), (0, 1, 0), -57.296, 169.023
            ),
            JointGeometry("J4_END", (2.906, -215.99, -0.66683), (1, 0, 0), 0, 85.944),
        )
    )
    display: DisplayHardwareProfile = field(default_factory=DisplayHardwareProfile)
    adaptation_note: str = (
        "J1-J3 origins and limits follow the official URDF. J4 is represented as the end joint; "
        "the VALE display mount replaces the stock gripper and requires final CAD calibration."
    )

    @property
    def upper_arm_length_mm(self) -> float:
        x, y, z = self.upper_arm_vector_mm
        return math.hypot(x, y, z)

    @property
    def forearm_length_mm(self) -> float:
        x, y, z = self.forearm_vector_mm
        return math.hypot(x, y, z)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
