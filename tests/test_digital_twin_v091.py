from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from vale.embodiment.expression import pose_library
from vale.embodiment.geometry import (
    ArmGeometry,
    RoArmM2SProfile,
    RobotDescription,
    default_robot_description,
)
from vale.embodiment.motion import (
    AttentionCascade,
    JointTrajectoryGenerator,
    MotionEngine,
    MotionState,
    MotionStyleProfile,
    TargetPose,
)
from vale.hardware.roarm import RoArmActuator

ROOT = Path(__file__).parents[1]
ASSETS = ROOT / "src" / "vale" / "control_room" / "static" / "assets" / "robot" / "roarm"


def test_official_urdf_import_has_four_joint_serial_hierarchy() -> None:
    description = RobotDescription.from_urdf(ASSETS / "roarm_description.urdf")
    assert description.root_link == "base_link"
    assert [joint.name for joint in description.joints] == [
        "base_link_to_link1",
        "link1_to_link2",
        "link2_to_link3",
        "link3_to_gripper_link",
    ]
    assert all(
        right.parent == left.child
        for left, right in zip(description.joints, description.joints[1:], strict=False)
    )
    assert all(
        (ASSETS / f"{name}.STL").is_file() for name in ("base_link", "link1", "link2", "link3")
    )


def test_known_zero_pose_forward_kinematics_matches_official_origins() -> None:
    transforms = default_robot_description().forward_kinematics({})
    wrist = transforms["vale_display_mount"]
    assert tuple(wrist[index][3] for index in range(3)) == pytest.approx(
        (0.0429084, -0.0006668, 0.5758644), abs=1e-5
    )
    changed = default_robot_description().forward_kinematics(
        {"link1_to_link2": 0.5, "link2_to_link3": math.pi / 2}
    )
    assert tuple(changed["vale_display_mount"][index][3] for index in range(3)) == pytest.approx(
        (0.113737, -0.000667, 0.446268), abs=1e-5
    )


def test_profile_separates_official_geometry_from_estimated_dynamics() -> None:
    profile = RoArmM2SProfile()
    assert profile.geometry_revision == "f06b2ed6c1ddc5b7690975fdbba84aab626a2229"
    assert profile.payload_kg == 0.5
    assert all(joint.geometry_source == "official" for joint in profile.joints)
    assert all("estimate" in joint.dynamics_source for joint in profile.joints)


def test_synchronized_quintic_arrival_and_continuous_endpoints() -> None:
    start = MotionState(
        target=TargetPose(),
        position=TargetPose(),
        velocity=TargetPose(3, -1, 2, 0.5),
        acceleration=TargetPose(0.2, 0, -0.1, 0),
        settled=False,
    )
    target = TargetPose(35, -40, 125, 60)
    trajectory = JointTrajectoryGenerator().plan(
        start, target, MotionStyleProfile.named("ATTENTIVE")
    )
    beginning = trajectory.sample(0)
    ending = trajectory.sample(trajectory.duration_seconds)
    assert beginning.position.values() == pytest.approx(start.position.values())
    assert beginning.velocity.values() == pytest.approx(start.velocity.values())
    assert ending.position.values() == pytest.approx(target.values())
    assert ending.velocity.values() == pytest.approx((0, 0, 0, 0))
    assert ending.acceleration.values() == pytest.approx((0, 0, 0, 0))


def test_motion_engine_is_delta_time_invariant_and_stable_target_has_no_jitter() -> None:
    target = TargetPose(22, -34, 119, 54)
    states = []
    for rate in (30, 60, 144):
        engine = MotionEngine()
        for _ in range(rate * 5):
            engine.step(target, 1 / rate, MotionStyleProfile.named("CALM"))
        states.append(engine.state)
    assert all(state.settled for state in states)
    for state in states:
        assert state.position.values() == pytest.approx(target.values())
        assert state.velocity.values() == pytest.approx((0, 0, 0, 0))


def test_attention_deadzone_and_eyes_first_cascade() -> None:
    cascade = AttentionCascade()
    small = cascade.update(0.04, 0.02, 0.9, 0.1)
    assert small.level == 1 and small.eyes_x == 0 and small.arm_x == 0
    medium = None
    for _ in range(20):
        medium = cascade.update(0.34, 0.0, 0.9, 0.05)
    assert medium is not None and medium.level == 2
    assert medium.eyes_x > 0 and medium.display_x > 0 and medium.arm_x == 0
    large = None
    for _ in range(30):
        large = cascade.update(0.75, 0.0, 0.9, 0.05)
    assert large is not None and large.level == 3 and large.arm_x > 0


def test_pose_library_stays_inside_official_joint_limits_and_clears_base() -> None:
    profile = RoArmM2SProfile()
    poses = pose_library().values()
    description = default_robot_description()
    for pose in poses:
        for value, joint in zip(pose.values(), profile.joints, strict=True):
            assert joint.minimum_deg <= value <= joint.maximum_deg
        angles = {
            joint.name: math.radians(value)
            for joint, value in zip(description.joints, pose.values(), strict=True)
        }
        wrist_height = description.forward_kinematics(angles)["vale_display_mount"][2][3]
        assert wrist_height > 0.30


def test_web_renderer_uses_three_official_meshes_and_canvas_face() -> None:
    static = ROOT / "src" / "vale" / "control_room" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    renderer = (static / "digital-twin.js").read_text(encoding="utf-8")
    app = (static / "app.js").read_text(encoding="utf-8")
    manifest = json.loads((ASSETS / "robot-description.json").read_text(encoding="utf-8"))
    assert "/vendor/three/three.min.js" in html and "digitalTwinHost" in html
    assert "/digital-twin.js" in html and "/app.js" in html
    assert "WebGLRenderer" in renderer and "STLLoader" in renderer
    assert "CanvasTexture" in renderer and "VALE_FACE_SURFACE_DFR1262" in renderer
    assert "OrbitControls" in renderer and "renderJointInspector" in app
    assert (
        "Math.sin" not in app.split("function currentTarget", 1)[1].split("function animate", 1)[0]
    )
    assert manifest["provenance"]["arm_kinematics"] == "official URDF"


def test_roarm_driver_wraps_official_json_joint_command() -> None:
    class FakeSerial:
        is_open = True

        def __init__(self) -> None:
            self.writes: list[bytes] = []

        def write(self, data: bytes) -> int:
            self.writes.append(data)
            return len(data)

        def readline(self) -> bytes:
            return b""

        def close(self) -> None:
            self.is_open = False

    actuator = RoArmActuator("COM_TEST")
    fake = FakeSerial()
    actuator._serial = fake  # type: ignore[assignment]
    actuator.send_joint_target(TargetPose(10, -20, 100, 45))
    payload = json.loads(fake.writes[-1])
    assert payload["T"] == 102
    assert payload["base"] == pytest.approx(math.radians(-10))
    assert payload["shoulder"] == pytest.approx(math.radians(20))
    assert payload["hand"] == pytest.approx(math.pi - math.radians(45))
    actuator.emergency_stop()
    assert json.loads(fake.writes[-1])["T"] == 123
    assert actuator.health()["estop_latched"] is True


def test_display_and_base_prototypes_are_explicitly_estimated() -> None:
    geometry = ArmGeometry()
    assert geometry.display.panel_width_mm == pytest.approx(162.56)
    assert geometry.provenance["arm_meshes"].startswith("official")
    assert geometry.provenance["display_mount"] == "VALE prototype"
    assert geometry.provenance["base_station"] == "VALE prototype"
