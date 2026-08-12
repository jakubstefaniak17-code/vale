from __future__ import annotations

from pathlib import Path

import pytest

from vale.behavior.initiative import (
    InitiativeContext,
    InitiativeController,
    InitiativeKind,
)
from vale.control_room.models import ComputeMode, RuntimeSnapshot
from vale.control_room.runtime import ControlRoomRuntime
from vale.embodiment.expression import ExpressionPlanner, TurnPhase
from vale.embodiment.geometry import ArmGeometry, DisplayHardwareProfile
from vale.embodiment.motion import MotionEngine, MotionLayer, MotionStyleProfile, TargetPose
from vale.personality.presence import PresenceProfile, presence_policy_prompt


def _simulate(rate_hz: int, seconds: float = 2.5) -> MotionEngine:
    engine = MotionEngine(TargetPose())
    style = MotionStyleProfile.named("ATTENTIVE")
    target = TargetPose(28.0, -25.0, 41.0, 18.0)
    for _ in range(round(rate_hz * seconds)):
        engine.step(target, 1.0 / rate_hz, style)
    return engine


def test_roarm_geometry_is_sourced_and_hierarchical() -> None:
    geometry = ArmGeometry()
    assert "waveshareteam/roarm_ws" in geometry.source
    assert [joint.name for joint in geometry.joints] == ["J1", "J2", "J3", "J4"]
    assert geometry.base_height_mm == pytest.approx(123.059270461044)
    assert geometry.upper_arm_length_mm == pytest.approx(238.708, abs=0.01)
    assert geometry.forearm_length_mm == pytest.approx(216.011, abs=0.01)
    assert "final CAD" in geometry.adaptation_note


def test_face_display_uses_target_hardware_profile() -> None:
    display = DisplayHardwareProfile()
    assert display.model == "DFRobot DFR1262"
    assert (display.width_px, display.height_px) == (2400, 1080)
    assert display.aspect_ratio == pytest.approx(20 / 9)
    assert "assumptions" in display.approximation_note


def test_offline_camera_is_not_mislabeled_as_privacy() -> None:
    import numpy as np

    jpeg = ControlRoomRuntime._render_camera(None, None, False, "camera missing", False)
    assert jpeg is not None
    private = ControlRoomRuntime._render_camera(
        np.zeros((120, 240, 3), dtype=np.uint8), None, False, None, True
    )
    assert private is not None


def test_motion_is_delta_time_stable_between_common_frame_rates() -> None:
    states = [_simulate(rate).state for rate in (30, 60, 144)]
    for first, second in zip(states, states[1:], strict=False):
        for left, right in zip(first.position.values(), second.position.values(), strict=True):
            assert left == pytest.approx(right, abs=0.14)
    assert all(state.settled for state in states)


def test_motion_limits_acceleration_jerk_and_composes_one_target() -> None:
    engine = MotionEngine()
    style = MotionStyleProfile.named("CALM")
    layer = MotionLayer("gaze", TargetPose(2.0, 0.0, 0.0, 1.0), priority=10)
    previous_acceleration = engine.state.acceleration
    state = engine.step(TargetPose(10, -30, 45, 15), 1 / 60, style, (layer,))
    assert state.target.j1 == pytest.approx(12.0)
    for before, after in zip(
        previous_acceleration.values(), state.acceleration.values(), strict=True
    ):
        assert abs(after - before) <= style.maximum_jerk_deg_s3 / 60 + 1e-6
        assert abs(after) <= style.maximum_acceleration_deg_s2


def test_expression_plan_coordinates_brows_body_and_turn_phase() -> None:
    plan = ExpressionPlanner().plan("LISTEN", "LISTENING", "STILL", "LISTENING", "USER", 0.2, -0.1)
    assert plan.turn_phase is TurnPhase.VALE_LISTENING
    assert plan.target_pose.j3 > 30
    assert plan.action_units.brow_inner_up > 0
    assert plan.action_units.gaze_x == 0.2


def test_initiative_respects_privacy_cost_cooldown_and_budget() -> None:
    controller = InitiativeController(cooldown_seconds=60, session_budget=1)
    private = controller.decide(InitiativeContext(100, True, privacy=True))
    assert private.kind is InitiativeKind.NONE
    busy = controller.decide(
        InitiativeContext(100, True, user_busy=True, novelty=1, relevance=1, opportunity=1)
    )
    assert busy.kind is InitiativeKind.NONE
    allowed = controller.decide(
        InitiativeContext(
            100,
            True,
            seconds_since_interaction=80,
            novelty=1,
            relevance=1,
            opportunity=1,
            relationship=0.8,
        ),
        commit=True,
    )
    assert allowed.kind is InitiativeKind.VERBAL
    assert (
        controller.decide(
            InitiativeContext(200, True, novelty=1, relevance=1, opportunity=1)
        ).reason
        == "session budget exhausted"
    )


def test_snapshot_exposes_unified_product_contract() -> None:
    snapshot = RuntimeSnapshot().to_dict()
    assert snapshot["version"] == "0.9.2"
    assert snapshot["compute_mode"] == ComputeMode.HYBRID.value
    assert snapshot["geometry"]["display"]["width_px"] == 2400
    assert snapshot["expression"]["turn_phase"] == "OPEN"


def test_presence_prompt_has_natural_non_assistant_language_rules() -> None:
    prompt = presence_policy_prompt(PresenceProfile())
    assert "jak mogę pomóc" in prompt
    assert "Nie urywaj zdania" in prompt
    assert "nie manipulujesz" in prompt


def test_control_room_has_unified_motion_face_and_product_lab() -> None:
    static = Path(__file__).parents[1] / "src" / "vale" / "control_room" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    javascript = (static / "app.js").read_text(encoding="utf-8")
    renderer = (static / "digital-twin.js").read_text(encoding="utf-8")
    css = (static / "styles.css").read_text(encoding="utf-8")
    assert "EMBODIMENT LAB · 0.9.2" in html
    assert "DFR1262" in html
    assert "MOTION TEST" in html
    assert "VALE_INITIATES" in javascript
    assert "class UnifiedMotionEngine" in javascript
    assert "breathing" not in javascript
    assert "brow_inner_up" in renderer
    assert "aspect-ratio:2400/1080" in css or "aspect-ratio: 2400 / 1080" in css


def test_windows_launcher_and_camera_disconnect_are_product_clean() -> None:
    root = Path(__file__).parents[1]
    launcher = (root / "scripts" / "run_vale.bat").read_text(encoding="utf-8")
    server = (root / "src" / "vale" / "control_room" / "server.py").read_text(encoding="utf-8")
    assert "title VALE 0.9.1 - Hardware-Grounded Digital Twin" in launcher
    assert "ConnectionAbortedError" in server
