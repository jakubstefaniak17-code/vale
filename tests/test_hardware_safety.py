from __future__ import annotations

import json
from typing import Any

import pytest

from tests.test_tracker import motion_config
from vale.common.config import SerialConfig, load_config
from vale.hardware.esp32_serial import SerialESP32Actuator
from vale.hardware.serial_servo import SerialHeadController
from vale.hardware.simulator import SimulatorActuator
from vale.motion.models import MotionCommand


def serial_config() -> SerialConfig:
    return SerialConfig("COM_TEST", 115200, 20, 0.1, connect_timeout_seconds=0.001)


class FakeSerial:
    def __init__(self, **kwargs: Any) -> None:
        del kwargs
        self.is_open = True
        self.commands: list[dict[str, Any]] = []
        self._reply = b""

    def reset_input_buffer(self) -> None:
        pass

    def write(self, data: bytes) -> None:
        command = json.loads(data.decode("utf-8"))
        self.commands.append(command)
        self._reply = json.dumps(
            {
                "ok": True,
                "protocol": 2,
                "firmware": "0.6.0-test",
                "watchdog_ms": 750,
                "motion_enabled": command["cmd"] == "enable",
                "estop_latched": command["cmd"] == "estop",
            }
        ).encode("utf-8")

    def readline(self) -> bytes:
        return self._reply

    def close(self) -> None:
        self.is_open = False


def test_serial_protocol_handshake_and_monotonic_sequence() -> None:
    transport = FakeSerial()
    controller = SerialHeadController(serial_config(), serial_factory=lambda **_: transport)
    controller.connect()
    controller.reset_estop()
    controller.enable_motion()
    controller.heartbeat()
    controller.emergency_stop()
    assert transport.commands[0] == {"cmd": "hello", "protocol": 2}
    sequences = [item["seq"] for item in transport.commands if "seq" in item]
    assert sequences == sorted(sequences) == list(range(1, len(sequences) + 1))


class FakeController:
    def __init__(self) -> None:
        self.connected = False
        self.motion_enabled = False
        self.estop_latched = False
        self.fail = False
        self.poses: list[object] = []
        self.transport_closed = False

    def _status(self) -> dict[str, object]:
        return {
            "ok": True,
            "protocol": 2,
            "firmware": "0.6.0-test",
            "watchdog_ms": 750,
            "motion_enabled": self.motion_enabled,
            "estop_latched": self.estop_latched,
        }

    def connect(self) -> None:
        self.connected = True
        self.transport_closed = False

    def status(self) -> dict[str, object]:
        return self._status()

    def send_pose(self, pose: object) -> None:
        if self.fail:
            raise RuntimeError("USB DISCONNECTED")
        self.poses.append(pose)

    def emergency_stop(self) -> None:
        self.estop_latched = True
        self.motion_enabled = False

    def reset_estop(self) -> dict[str, object]:
        self.estop_latched = False
        self.motion_enabled = False
        return self._status()

    def enable_motion(self) -> dict[str, object]:
        if self.estop_latched:
            raise RuntimeError("E_STOP_LATCHED")
        self.motion_enabled = True
        return self._status()

    def disable_motion(self) -> dict[str, object]:
        self.motion_enabled = False
        return self._status()

    def heartbeat(self) -> dict[str, object]:
        if self.fail:
            raise RuntimeError("USB DISCONNECTED")
        return self._status()

    def disconnect_transport(self) -> None:
        self.transport_closed = True
        self.connected = False

    def close(self) -> None:
        self.connected = False


def hardware(controller: FakeController) -> SerialESP32Actuator:
    return SerialESP32Actuator(serial_config(), motion_config(), controller=controller)  # type: ignore[arg-type]


def test_simulator_and_esp32_receive_same_final_motion_command() -> None:
    command = MotionCommand(1.0, 91.5, 89.0)
    simulator = SimulatorActuator(motion_config())
    simulator.connect()
    controller = FakeController()
    esp32 = hardware(controller)
    esp32.connect()
    esp32.enable_motion()
    simulator.set_pose(command, 0.05)
    esp32.set_pose(command, 0.05)
    assert simulator.last_command == esp32.last_command == command
    assert controller.poses == [command.pose]


def test_estop_is_latched_and_reset_does_not_enable_motion() -> None:
    controller = FakeController()
    actuator = hardware(controller)
    actuator.connect()
    actuator.enable_motion()
    actuator.stop()
    blocked = MotionCommand(2.0, 100.0, 90.0)
    actuator.set_pose(blocked, 0.05)
    assert controller.poses == []
    actuator.reset_estop()
    actuator.set_pose(blocked, 0.05)
    assert controller.poses == []
    actuator.enable_motion()
    actuator.set_pose(blocked, 0.05)
    assert controller.poses == [blocked.pose]


def test_serial_disconnect_fails_closed_and_reconnect_never_auto_enables() -> None:
    controller = FakeController()
    actuator = hardware(controller)
    actuator.connect()
    actuator.enable_motion()
    controller.fail = True
    actuator.poll(1.0)
    health = actuator.health()
    assert not health["connected"] and not health["motion_enabled"]
    assert controller.transport_closed
    controller.fail = False
    actuator.poll(3.1)
    health = actuator.health()
    assert health["connected"] and not health["motion_enabled"]


def test_safe_bench_profile_is_narrow_and_slow() -> None:
    config = load_config("config/safe_bench_test.yaml")
    assert config.motion.pan.maximum_deg - config.motion.pan.minimum_deg <= 6.0
    assert config.motion.tilt.maximum_deg - config.motion.tilt.minimum_deg <= 6.0
    assert config.motion.maximum_speed_deg_per_second <= 8.0
    assert config.app.actuator_mode == "serial_esp32"


def test_incompatible_firmware_fails_preflight() -> None:
    controller = FakeController()
    original = controller._status
    controller._status = lambda: {**original(), "protocol": 1}  # type: ignore[method-assign]
    with pytest.raises(RuntimeError, match="INCOMPATIBLE"):
        hardware(controller).connect()
