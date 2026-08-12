from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from typing import Protocol

import serial

from vale.embodiment.geometry import RoArmM2SProfile
from vale.embodiment.joint_mapping import (
    DEFAULT_JOINT_MAPPING,
    JointAngleDomain,
    JointAngles,
)
from vale.embodiment.motion import TargetPose


class SerialTransport(Protocol):
    is_open: bool

    def write(self, data: bytes) -> int: ...

    def readline(self) -> bytes: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class RoArmJointState:
    position_deg: TargetPose = field(default_factory=TargetPose)
    torque: TargetPose = field(default_factory=lambda: TargetPose(0, 0, 0, 0))
    timestamp: float = 0.0


@dataclass(frozen=True, slots=True)
class RoArmTrajectoryPoint:
    time_from_start_seconds: float
    position_deg: TargetPose
    velocity_deg_s: TargetPose = field(default_factory=lambda: TargetPose(0, 0, 0, 0))
    acceleration_deg_s2: TargetPose = field(default_factory=lambda: TargetPose(0, 0, 0, 0))


@dataclass(frozen=True, slots=True)
class RoArmTelemetry:
    connected: bool
    estop_latched: bool
    last_command_at: float | None
    last_feedback_at: float | None
    command_count: int
    feedback_count: int
    protocol: str = "Waveshare JSON serial / HTTP command set"
    source: str = "waveshareteam/roarm_m2 RoArm-M2_example/json_cmd.h"


class RoArmActuator:
    """Inactive-by-default adapter for the official RoArm-M2-S JSON protocol."""

    def __init__(self, port: str, baud_rate: int = 115200) -> None:
        self.port = port
        self.baud_rate = baud_rate
        self._serial: SerialTransport | None = None
        self._estop_latched = False
        self._last_command_at: float | None = None
        self._last_feedback_at: float | None = None
        self._command_count = 0
        self._feedback_count = 0
        self._joint_state = RoArmJointState()

    def connect(self) -> None:
        if self._serial is not None and self._serial.is_open:
            return
        self._serial = serial.Serial(self.port, self.baud_rate, timeout=0.35)
        self._send({"T": 605, "cmd": 0})

    def disconnect(self) -> None:
        if self._serial is not None:
            self._serial.close()
        self._serial = None

    def get_joint_state(self) -> RoArmJointState:
        self._require_connection()
        self._send({"T": 105})
        assert self._serial is not None
        raw = self._serial.readline().decode("utf-8", errors="replace").strip()
        if not raw:
            return self._joint_state
        payload = json.loads(raw)
        if int(payload.get("T", -1)) != 1051:
            return self._joint_state
        hardware = JointAngles(
            JointAngleDomain.HARDWARE,
            TargetPose(
                float(payload.get("b", 0.0)),
                float(payload.get("s", 0.0)),
                float(payload.get("e", 0.0)),
                float(payload.get("t", math.pi)),
            ),
        )
        pose = DEFAULT_JOINT_MAPPING.hardware_to_logical(hardware).degrees()
        torque = TargetPose(
            float(payload.get("torB", 0.0)),
            float(payload.get("torS", 0.0)),
            float(payload.get("torE", 0.0)),
            float(payload.get("torH", 0.0)),
        )
        self._last_feedback_at = time.monotonic()
        self._feedback_count += 1
        self._joint_state = RoArmJointState(pose, torque, self._last_feedback_at)
        return self._joint_state

    def send_joint_target(
        self,
        target: TargetPose,
        *,
        speed_deg_s: float = 12.0,
        acceleration_deg_s2: float = 10.0,
    ) -> None:
        self._require_motion()
        profile = RoArmM2SProfile()
        for value, joint in zip(target.values(), profile.joints, strict=True):
            if not joint.minimum_deg <= value <= joint.maximum_deg:
                raise ValueError(
                    f"{joint.name} logical target {value:.3f} deg is outside "
                    f"[{joint.minimum_deg:.3f}, {joint.maximum_deg:.3f}]"
                )
        logical = JointAngles.from_degrees(JointAngleDomain.LOGICAL, target)
        hardware = DEFAULT_JOINT_MAPPING.logical_to_hardware(logical).radians
        self._send(
            {
                "T": 102,
                "base": hardware.j1,
                "shoulder": hardware.j2,
                "elbow": hardware.j3,
                "hand": hardware.j4,
                "spd": math.radians(max(0.0, speed_deg_s)),
                "acc": min(22.5, max(0.0, acceleration_deg_s2)),
            }
        )

    def send_trajectory(self, points: tuple[RoArmTrajectoryPoint, ...]) -> None:
        self._require_motion()
        started = time.monotonic()
        for point in points:
            delay = point.time_from_start_seconds - (time.monotonic() - started)
            if delay > 0:
                time.sleep(delay)
            speed = max(abs(value) for value in point.velocity_deg_s.values())
            acceleration = max(abs(value) for value in point.acceleration_deg_s2.values())
            self.send_joint_target(
                point.position_deg,
                speed_deg_s=speed,
                acceleration_deg_s2=acceleration,
            )

    def emergency_stop(self) -> None:
        self._estop_latched = True
        if self._serial is not None and self._serial.is_open:
            self._send({"T": 123, "m": 0, "axis": 0, "cmd": 0, "spd": 0})

    def reset_estop(self) -> None:
        self._estop_latched = False

    def health(self) -> dict[str, object]:
        profile = RoArmM2SProfile()
        return {
            **asdict(self.telemetry()),
            "port": self.port,
            "baud_rate": self.baud_rate,
            "feedback": "real encoder/torque feedback when connected",
            "eoat": {
                "required_mode": "wrist",
                "mode": profile.wrist_eoat_mode,
                "mode_command": profile.wrist_eoat_mode_command,
                "custom_tool_geometry": profile.custom_tool_geometry_command,
                "automatically_configured": False,
            },
        }

    def telemetry(self) -> RoArmTelemetry:
        return RoArmTelemetry(
            connected=self._serial is not None and self._serial.is_open,
            estop_latched=self._estop_latched,
            last_command_at=self._last_command_at,
            last_feedback_at=self._last_feedback_at,
            command_count=self._command_count,
            feedback_count=self._feedback_count,
        )

    def close(self) -> None:
        self.disconnect()

    def _send(self, payload: dict[str, object]) -> None:
        self._require_connection()
        assert self._serial is not None
        self._serial.write((json.dumps(payload, separators=(",", ":")) + "\n").encode())
        self._last_command_at = time.monotonic()
        self._command_count += 1

    def _require_connection(self) -> None:
        if self._serial is None or not self._serial.is_open:
            raise RuntimeError("RoArm-M2-S is not connected")

    def _require_motion(self) -> None:
        self._require_connection()
        if self._estop_latched:
            raise RuntimeError("E_STOP_LATCHED")
