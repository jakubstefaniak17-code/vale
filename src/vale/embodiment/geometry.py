from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path

WAVESHARE_DESCRIPTION_SOURCE = (
    "https://github.com/waveshareteam/roarm_ws_em0/tree/ros2-humble/"
    "src/roarm_main/roarm_description"
)
WAVESHARE_DESCRIPTION_REVISION = "f06b2ed6c1ddc5b7690975fdbba84aab626a2229"

type Vector3 = tuple[float, float, float]
type Matrix3 = tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]
type Matrix4 = tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]


@dataclass(frozen=True, slots=True)
class MeshVisual:
    filename: str
    origin_m: Vector3 = (0.0, 0.0, 0.0)
    rpy_rad: Vector3 = (0.0, 0.0, 0.0)
    source: str = "official"


@dataclass(frozen=True, slots=True)
class RobotLink:
    name: str
    mass_kg: float | None = None
    visual: MeshVisual | None = None


@dataclass(frozen=True, slots=True)
class RobotJoint:
    name: str
    parent: str
    child: str
    origin_m: Vector3
    rpy_rad: Vector3
    axis: Vector3
    lower_rad: float
    upper_rad: float
    kind: str = "revolute"
    source: str = "official"

    def clamp(self, radians: float) -> float:
        return min(self.upper_rad, max(self.lower_rad, radians))


@dataclass(frozen=True, slots=True)
class RobotDescription:
    """URDF-backed serial robot description and deterministic transform tree."""

    name: str
    links: tuple[RobotLink, ...]
    joints: tuple[RobotJoint, ...]
    source: str = WAVESHARE_DESCRIPTION_SOURCE
    source_revision: str = WAVESHARE_DESCRIPTION_REVISION
    license: str = "MIT (roarm_description package.xml)"

    @classmethod
    def from_urdf(cls, source: str | Path) -> RobotDescription:
        if isinstance(source, Path) or "<robot" not in str(source):
            root = ET.parse(Path(source)).getroot()
        else:
            root = ET.fromstring(str(source))
        links: list[RobotLink] = []
        for node in root.findall("link"):
            visual_node = node.find("visual")
            visual = None
            if visual_node is not None:
                mesh_node = visual_node.find("geometry/mesh")
                if mesh_node is not None and mesh_node.get("filename"):
                    origin = visual_node.find("origin")
                    visual = MeshVisual(
                        mesh_node.get("filename", ""),
                        _vector(origin.get("xyz") if origin is not None else None),
                        _vector(origin.get("rpy") if origin is not None else None),
                    )
            mass_node = node.find("inertial/mass")
            links.append(
                RobotLink(
                    node.get("name", "unnamed"),
                    float(mass_node.get("value", "0")) if mass_node is not None else None,
                    visual,
                )
            )
        joints: list[RobotJoint] = []
        for node in root.findall("joint"):
            if node.get("type") == "fixed":
                continue
            origin = node.find("origin")
            axis = node.find("axis")
            limit = node.find("limit")
            parent = node.find("parent")
            child = node.find("child")
            if parent is None or child is None:
                raise ValueError("URDF joint is missing parent or child")
            joints.append(
                RobotJoint(
                    name=node.get("name", "unnamed"),
                    parent=parent.get("link", ""),
                    child=child.get("link", ""),
                    origin_m=_vector(origin.get("xyz") if origin is not None else None),
                    rpy_rad=_vector(origin.get("rpy") if origin is not None else None),
                    axis=_vector(axis.get("xyz") if axis is not None else "1 0 0"),
                    lower_rad=float(limit.get("lower", "-3.1415926"))
                    if limit is not None
                    else -math.pi,
                    upper_rad=float(limit.get("upper", "3.1415926"))
                    if limit is not None
                    else math.pi,
                    kind=node.get("type", "revolute"),
                )
            )
        return cls(root.get("name", "robot"), tuple(links), tuple(joints))

    def forward_kinematics(self, joint_positions_rad: dict[str, float]) -> dict[str, Matrix4]:
        transforms: dict[str, Matrix4] = {self.root_link: _identity()}
        unresolved = list(self.joints)
        while unresolved:
            progressed = False
            for joint in tuple(unresolved):
                parent = transforms.get(joint.parent)
                if parent is None:
                    continue
                angle = joint.clamp(float(joint_positions_rad.get(joint.name, 0.0)))
                origin = _transform(joint.origin_m, joint.rpy_rad)
                motion = _axis_angle(joint.axis, angle)
                transforms[joint.child] = _multiply(_multiply(parent, origin), motion)
                unresolved.remove(joint)
                progressed = True
            if not progressed:
                names = ", ".join(joint.name for joint in unresolved)
                raise ValueError(f"Disconnected or cyclic URDF joints: {names}")
        return transforms

    @property
    def root_link(self) -> str:
        children = {joint.child for joint in self.joints}
        return next(
            (link.name for link in self.links if link.name not in children), self.links[0].name
        )


@dataclass(frozen=True, slots=True)
class JointGeometry:
    name: str
    urdf_name: str
    origin_mm: Vector3
    rpy_rad: Vector3
    axis: Vector3
    minimum_deg: float
    maximum_deg: float
    zero_deg: float
    maximum_velocity_deg_s: float
    maximum_acceleration_deg_s2: float
    maximum_jerk_deg_s3: float
    geometry_source: str = "official"
    dynamics_source: str = "VALE conservative estimate; official URDF publishes zero limits"
    limit_source: str = "official URDF"


@dataclass(frozen=True, slots=True)
class DisplayHardwareProfile:
    model: str = "DFRobot DFR1262"
    diagonal_inches: float = 6.67
    width_px: int = 2400
    height_px: int = 1080
    panel_width_mm: float = 162.56
    panel_height_mm: float = 74.46
    housing_width_mm: float = 171.0
    housing_height_mm: float = 83.0
    housing_depth_mm: float = 16.0
    mass_estimate_g: float = 155.0
    source: str = "https://www.dfrobot.com/product-3113.html"
    geometry_source: str = "panel: manufacturer; housing and mass: VALE prototype estimate"
    approximation_note: str = (
        "Housing, mount and mass are VALE prototype assumptions pending final CAD validation."
    )

    @property
    def aspect_ratio(self) -> float:
        return self.width_px / self.height_px


@dataclass(frozen=True, slots=True)
class ValeHeadGeometry:
    """Fixed v0.9.2 CAD contract from the RoArm J4 frame to the visible face.

    The rotation is independent of the scene viewer. It is a provisional adapter
    datum chosen so DISPLAY_FACE is upright and looks along BASE -Y at the VALE
    neutral head pose. It must be replaced by measured CAD before hardware release.
    """

    model: str = "VALE_HEAD_V01"
    j4_to_mount_offset_mm: Vector3 = (42.0, 0.0, 0.0)
    j4_to_mount_rotation: Matrix3 = (
        (0.544635954402, 0.838672568511, 0.0),
        (-0.000003080616, 0.000002000560, 0.999999999993),
        (0.838672568505, -0.544635954399, 0.000003673205),
    )
    mount_to_face_offset_mm: Vector3 = (0.0, 0.0, 62.5)
    face_forward_axis: Vector3 = (0.0, 0.0, 1.0)
    face_up_axis: Vector3 = (0.0, 1.0, 0.0)
    active_area_mm: tuple[float, float] = (162.56, 74.46)
    bezel_size_mm: tuple[float, float, float] = (171.0, 83.0, 16.0)
    rear_housing_size_mm: tuple[float, float, float] = (130.0, 51.0, 18.0)
    neck_interface_mm: tuple[float, float, float] = (55.0, 40.0, 32.0)
    source: str = "VALE_HEAD_V01 provisional mechanical datum"
    validation: str = "simulation-calibrated; pending measured CAD and physical load test"


@dataclass(frozen=True, slots=True)
class CoordinateFrameContract:
    frames: tuple[str, ...] = (
        "WORLD",
        "BASE",
        "CAMERA",
        "J1",
        "J2",
        "J3",
        "J4",
        "DISPLAY_MOUNT",
        "DISPLAY_FACE",
        "ATTENTION_TARGET",
    )
    base_axes: str = "+X arm reference, +Y rear, +Z up; nominal user direction is -Y"
    display_forward_definition: str = (
        "unit +Z axis of DISPLAY_FACE transformed into BASE; never derived from viewer camera"
    )


@dataclass(frozen=True, slots=True)
class RoArmM2SProfile:
    """Hardware profile separating official kinematics from VALE assumptions."""

    model: str = "Waveshare RoArm-M2-S"
    geometry_source: str = WAVESHARE_DESCRIPTION_SOURCE
    geometry_revision: str = WAVESHARE_DESCRIPTION_REVISION
    wrist_configuration: str = "EoAT wrist; stock gripper replaced by VALE_DISPLAY_MOUNT"
    wrist_eoat_mode: int = 1
    wrist_eoat_mode_command: str = '{"T":1,"mode":1}'
    wrist_hardware_range_rad: tuple[float, float] = (1.08, 5.20)
    wrist_configuration_source: str = "https://www.waveshare.com/wiki/RoArm-M2-S_EoAT_Setting"
    custom_tool_geometry_command: str = '{"T":2,"pos":TBD,"ea":TBD,"eb":TBD}'
    payload_kg: float = 0.5
    payload_reach_m: float = 0.5
    robot_mass_kg_max: float = 0.85
    joints: tuple[JointGeometry, ...] = field(default_factory=lambda: _official_joints())

    def limits_deg(self) -> dict[str, tuple[float, float]]:
        return {joint.name: (joint.minimum_deg, joint.maximum_deg) for joint in self.joints}


@dataclass(frozen=True, slots=True)
class ArmGeometry:
    """Public geometry contract exposed to the browser and future actuator."""

    model: str = "Waveshare RoArm-M2-S"
    source: str = WAVESHARE_DESCRIPTION_SOURCE
    source_revision: str = WAVESHARE_DESCRIPTION_REVISION
    base_height_mm: float = 123.059270461044
    shoulder_offset_mm: Vector3 = (10.0000008759151, 0.0, 123.059270461044)
    upper_arm_vector_mm: Vector3 = (236.815132922094, 30.0023995170449, 0.0)
    forearm_vector_mm: Vector3 = (2.906, -215.99, -0.66683)
    original_tcp_vector_mm: Vector3 = (2.0, -280.2, 0.0)
    display_mount_offset_mm: Vector3 = (42.0, 0.0, 0.0)
    joints: tuple[JointGeometry, ...] = field(default_factory=lambda: _official_joints())
    display: DisplayHardwareProfile = field(default_factory=DisplayHardwareProfile)
    base_station_mm: Vector3 = (240.0, 205.0, 92.0)
    camera_position_mm: Vector3 = (0.0, -89.0, 76.0)
    camera_fov_deg: float = 78.0
    camera_vertical_fov_deg: float = 49.0
    head: ValeHeadGeometry = field(default_factory=ValeHeadGeometry)
    frames: CoordinateFrameContract = field(default_factory=CoordinateFrameContract)
    provenance: dict[str, str] = field(
        default_factory=lambda: {
            "arm_kinematics": "official URDF",
            "arm_meshes": "official roarm_description MIT package",
            "display_panel": "manufacturer dimensions",
            "display_mount": "VALE prototype",
            "display_frames": "VALE_HEAD_V01 fixed provisional CAD datum",
            "wrist_limits": "official Waveshare EoAT wrist range mapped into VALE logical",
            "base_station": "VALE prototype",
            "camera_mount": "VALE prototype",
            "dynamic_limits": "VALE conservative estimate pending physical validation",
        }
    )
    adaptation_note: str = (
        "J1-J4 transforms and mechanical meshes follow the official URDF. The display mount, "
        "housing, computer base and camera mount are explicitly marked VALE prototypes pending "
        "final CAD validation."
    )

    @property
    def upper_arm_length_mm(self) -> float:
        return math.sqrt(sum(value * value for value in self.upper_arm_vector_mm))

    @property
    def forearm_length_mm(self) -> float:
        return math.sqrt(sum(value * value for value in self.forearm_vector_mm))

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def default_robot_description() -> RobotDescription:
    links = (
        RobotLink("base_link", 0.326392759093976, MeshVisual("base_link.STL")),
        RobotLink("link1", 0.0928887601998397, MeshVisual("link1.STL")),
        RobotLink("link2", 0.0895817175833772, MeshVisual("link2.STL")),
        RobotLink("link3", 0.123009044986454, MeshVisual("link3.STL")),
        RobotLink("vale_display_mount", None, None),
    )
    joints = tuple(
        RobotJoint(
            joint.urdf_name,
            ("base_link", "link1", "link2", "link3")[index],
            ("link1", "link2", "link3", "vale_display_mount")[index],
            tuple(value / 1000 for value in joint.origin_mm),  # type: ignore[arg-type]
            joint.rpy_rad,
            joint.axis,
            math.radians(joint.minimum_deg),
            math.radians(joint.maximum_deg),
        )
        for index, joint in enumerate(_official_joints())
    )
    return RobotDescription("RoArm-M2-S + VALE wrist", links, joints)


def _official_joints() -> tuple[JointGeometry, ...]:
    return (
        JointGeometry(
            "J1",
            "base_link_to_link1",
            (10.0000008759151, 0, 123.059270461044),
            (0, 0, 0),
            (0, 0, -1),
            -180,
            180,
            0,
            42,
            75,
            320,
        ),
        JointGeometry(
            "J2",
            "link1_to_link2",
            (0, 0, 0),
            (-math.pi / 2, -math.pi / 2, 0),
            (0, 0, -1),
            -90,
            90,
            0,
            28,
            55,
            220,
        ),
        JointGeometry(
            "J3",
            "link2_to_link3",
            (236.815132922094, 30.0023995170449, 0),
            (0, 0, math.pi / 2),
            (0, 0, 1),
            math.degrees(-1),
            math.degrees(3.1416),
            90,
            38,
            80,
            300,
        ),
        JointGeometry(
            "J4",
            "link3_to_gripper_link",
            (2.906, -215.99, -0.66683),
            (-1.5708, 0, -1.5708),
            (0, 0, 1),
            math.degrees(math.pi - 5.20),
            math.degrees(math.pi - 1.08),
            0,
            55,
            120,
            520,
            limit_source=(
                "official Waveshare EoAT wrist hardware range 1.08..5.20 rad, "
                "mapped by hardware=pi-logical"
            ),
        ),
    )


def _vector(value: str | None) -> Vector3:
    if not value:
        return (0.0, 0.0, 0.0)
    values = tuple(float(item) for item in value.split())
    if len(values) != 3:
        raise ValueError(f"Expected three vector values, got {value!r}")
    return values


def _identity() -> Matrix4:
    return ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


def _multiply(left: Matrix4, right: Matrix4) -> Matrix4:
    return tuple(
        tuple(sum(left[row][k] * right[k][column] for k in range(4)) for column in range(4))
        for row in range(4)
    )  # type: ignore[return-value]


def _transform(xyz: Vector3, rpy: Vector3) -> Matrix4:
    roll, pitch, yaw = rpy
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    return (
        (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr, xyz[0]),
        (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr, xyz[1]),
        (-sp, cp * sr, cp * cr, xyz[2]),
        (0, 0, 0, 1),
    )


def _axis_angle(axis: Vector3, angle: float) -> Matrix4:
    length = math.sqrt(sum(value * value for value in axis))
    if length <= 1e-12:
        return _identity()
    x, y, z = (value / length for value in axis)
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return (
        (t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0),
        (t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0),
        (t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0),
        (0, 0, 0, 1),
    )
