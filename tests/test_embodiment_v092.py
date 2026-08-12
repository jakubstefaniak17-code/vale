from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from vale.embodiment.joint_mapping import (
    DEFAULT_JOINT_MAPPING,
    JointAngleDomain,
    JointAngles,
)
from vale.embodiment.kinematics import (
    MECHANICAL_HOME,
    AttentionTarget,
    CameraAttentionProjector,
    HeadKinematics,
    HeadPoseSolver,
    MotionIntent,
)
from vale.embodiment.motion import TargetPose
from vale.hardware.roarm import RoArmActuator

ROOT = Path(__file__).parents[1]


def test_joint_domains_round_trip_and_j4_matches_official_driver() -> None:
    logical = JointAngles.from_degrees(
        JointAngleDomain.LOGICAL, TargetPose(10.0, -20.0, 100.0, 45.0)
    )
    hardware = DEFAULT_JOINT_MAPPING.logical_to_hardware(logical)
    assert hardware.radians.values() == pytest.approx(
        (
            math.radians(-10.0),
            math.radians(20.0),
            math.radians(100.0),
            math.pi - math.radians(45.0),
        )
    )
    recovered = DEFAULT_JOINT_MAPPING.hardware_to_logical(hardware)
    assert recovered.degrees().values() == pytest.approx(logical.degrees().values())


def test_hardware_feedback_uses_the_same_inverse_mapping() -> None:
    class FakeSerial:
        is_open = True

        def write(self, data: bytes) -> int:
            return len(data)

        def readline(self) -> bytes:
            return json.dumps(
                {
                    "T": 1051,
                    "b": math.radians(-10),
                    "s": math.radians(20),
                    "e": math.radians(100),
                    "t": math.pi - math.radians(45),
                }
            ).encode()

        def close(self) -> None:
            self.is_open = False

    actuator = RoArmActuator("COM_TEST")
    actuator._serial = FakeSerial()  # type: ignore[assignment]
    assert actuator.get_joint_state().position_deg.values() == pytest.approx(
        (10.0, -20.0, 100.0, 45.0)
    )
    assert actuator.health()["eoat"]["automatically_configured"] is False  # type: ignore[index]


def test_frame_chain_exposes_all_named_frames_and_fixed_display_forward() -> None:
    kinematics = HeadKinematics()
    target = AttentionTarget.preset("CENTER")
    frames = kinematics.frame_transforms(TargetPose(0.0, -8.0, 25.0, 0.0), target)
    assert set(frames) == {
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
    }
    head = kinematics.forward(TargetPose(0.0, -8.0, 25.0, 0.0))
    assert head.position_m == pytest.approx((0.215617187, -0.063166830, 0.568180191), abs=1e-7)
    assert head.forward == pytest.approx((0.0, -1.0, 0.0), abs=1e-6)
    assert head.up == pytest.approx((0.0, 0.0, 1.0), abs=1e-6)


def test_viewer_camera_is_not_part_of_robot_geometry() -> None:
    renderer = (
        ROOT / "src" / "vale" / "control_room" / "static" / "digital-twin.js"
    ).read_text(encoding="utf-8")
    assert "displayMount.lookAt" not in renderer
    assert "j4_to_mount_rotation" in renderer
    assert "setFromRotationMatrix" in renderer
    assert "urdfRotation" in renderer
    assert 'object.rotation.set(rpy[0]' not in renderer
    assert "updateEngineeringVectors" in renderer


def test_motion_lab_uses_head_pose_solver_not_direct_joint_tracking() -> None:
    static = ROOT / "src" / "vale" / "control_room" / "static"
    app = (static / "app.js").read_text(encoding="utf-8")
    html = (static / "index.html").read_text(encoding="utf-8")
    manifest = (
        static / "assets" / "robot" / "roarm" / "robot-description.json"
    ).read_text(encoding="utf-8")
    current_target = app.split("function currentTarget", 1)[1].split(
        "function currentPoseError", 1
    )[0]
    assert "attentionOutput.armX" not in current_target
    assert 'return {...solvedPose}' in current_target
    assert "/api/motion/solve" in app and "TRACK FACE" in app
    assert "VALE NEUTRAL" in html and "MECHANICAL HOME" in html
    assert '"schema": "vale.robot-description.v2"' in manifest
    assert '"j4_to_mount_rotation"' in manifest


@pytest.mark.parametrize("preset", ["LEFT_30", "RIGHT_30", "UP_15", "DOWN_15"])
def test_head_pose_solver_aligns_display_and_respects_limits(preset: str) -> None:
    solver = HeadPoseSolver()
    solution = solver.solve(AttentionTarget.preset(preset))
    assert solution.target_alignment_error_deg < 3.0
    assert solution.position_error_m < 0.11
    assert solution.minimum_limit_margin_deg >= -1e-8
    assert solution.logical_angles_deg.j4 <= 118.121


def test_solver_moves_arm_not_only_wrist_and_neutral_is_not_mechanical_home() -> None:
    solver = HeadPoseSolver()
    side = solver.solve(AttentionTarget.preset("LEFT_30"))
    delta = tuple(
        abs(a - b)
        for a, b in zip(side.logical_angles_deg.values(), (0.0, -8.0, 25.0, 0.0), strict=True)
    )
    assert delta[0] > 10.0
    assert sum(change > 1.0 for change in delta[:3]) >= 2
    neutral = solver.solve_neutral().logical_angles_deg
    assert neutral.values() != MECHANICAL_HOME.values()
    assert solver.kinematics.forward(neutral).forward == pytest.approx((0.0, -1.0, 0.0), abs=1e-5)


def test_camera_observation_becomes_base_frame_attention_target() -> None:
    projector = CameraAttentionProjector()
    center = projector.project(0.0, 0.0, depth_m=0.85)
    left = projector.project(-0.5, 0.0, depth_m=0.85)
    up = projector.project(0.0, -0.5, depth_m=0.85)
    assert center.frame == "BASE" and center.source == "FACE_TRACK"
    assert center.position_m[1] < -0.8
    assert left.position_m[0] < center.position_m[0]
    assert up.position_m[2] > center.position_m[2]


def test_motion_intent_does_not_expose_joint_commands() -> None:
    intent = MotionIntent(AttentionTarget.preset("CENTER"))
    assert intent.mode == "ATTEND" and intent.motion_scale == pytest.approx(0.7)
    assert not hasattr(intent, "j1")


def test_small_target_change_keeps_ik_configuration_continuous() -> None:
    solver = HeadPoseSolver()
    first = solver.solve(AttentionTarget((0.21, -0.95, 0.56)))
    second = solver.solve(
        AttentionTarget((0.22, -0.95, 0.56)), current=first.logical_angles_deg
    )
    maximum_jump = max(
        abs(left - right)
        for left, right in zip(
            first.logical_angles_deg.values(),
            second.logical_angles_deg.values(),
            strict=True,
        )
    )
    assert maximum_jump < 2.0


def test_near_and_far_targets_change_full_body_solution() -> None:
    solver = HeadPoseSolver()
    near = solver.solve(AttentionTarget.preset("NEAR")).logical_angles_deg
    far = solver.solve(AttentionTarget.preset("FAR")).logical_angles_deg
    difference = max(abs(a - b) for a, b in zip(near.values(), far.values(), strict=True))
    assert difference > 0.5
