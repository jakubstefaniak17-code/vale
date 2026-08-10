from __future__ import annotations

from tests.test_tracker import motion_config
from vale.hardware.simulator import SimulatorActuator
from vale.motion.models import MotionCommand


def test_simulator_implements_motion_command_contract() -> None:
    actuator = SimulatorActuator(motion_config())
    actuator.connect()
    state = actuator.set_pose(MotionCommand(0.0, 120.0, 90.0), 0.02)
    assert state.desired_pose.pan_deg == 120.0
    assert state.actual_pose.pan_deg == 120.0
    assert actuator.last_command == MotionCommand(0.0, 120.0, 90.0)
    assert actuator.health()["connected"] is True
    actuator.close()
