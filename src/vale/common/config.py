from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True, slots=True)
class AxisConfig:
    minimum_deg: float
    maximum_deg: float
    neutral_deg: float
    invert: bool
    proportional_gain: float

    def validate(self, name: str) -> None:
        if self.minimum_deg >= self.maximum_deg:
            raise ValueError(f"{name}: minimum_deg must be lower than maximum_deg")
        if not self.minimum_deg <= self.neutral_deg <= self.maximum_deg:
            raise ValueError(f"{name}: neutral_deg must be inside configured limits")
        if self.proportional_gain <= 0:
            raise ValueError(f"{name}: proportional_gain must be positive")


@dataclass(frozen=True, slots=True)
class MotionConfig:
    pan: AxisConfig
    tilt: AxisConfig
    dead_zone_x: float
    dead_zone_y: float
    smoothing_alpha: float
    maximum_speed_deg_per_second: float
    maximum_acceleration_deg_per_second2: float
    lost_target_hold_seconds: float
    neutral_return_delay_seconds: float
    neutral_return_speed_deg_per_second: float

    def validate(self) -> None:
        self.pan.validate("pan")
        self.tilt.validate("tilt")
        for name, value in (
            ("dead_zone_x", self.dead_zone_x),
            ("dead_zone_y", self.dead_zone_y),
        ):
            if not 0 <= value < 1:
                raise ValueError(f"{name} must be in [0, 1)")
        if not 0 < self.smoothing_alpha <= 1:
            raise ValueError("smoothing_alpha must be in (0, 1]")
        if self.maximum_speed_deg_per_second <= 0:
            raise ValueError("maximum_speed_deg_per_second must be positive")
        if self.maximum_acceleration_deg_per_second2 <= 0:
            raise ValueError("maximum_acceleration_deg_per_second2 must be positive")
        if self.lost_target_hold_seconds < 0:
            raise ValueError("lost_target_hold_seconds must not be negative")
        if self.neutral_return_delay_seconds < 0:
            raise ValueError("neutral_return_delay_seconds must not be negative")
        if self.neutral_return_speed_deg_per_second <= 0:
            raise ValueError("neutral_return_speed_deg_per_second must be positive")


@dataclass(frozen=True, slots=True)
class AppConfig:
    simulation: bool
    camera_index: int
    video_path: str | None
    frame_width: int
    frame_height: int
    target_fps: int
    show_camera_preview: bool
    show_robot_face: bool
    show_motion_simulation: bool


@dataclass(frozen=True, slots=True)
class SerialConfig:
    port: str
    baudrate: int
    command_rate_hz: int
    timeout_seconds: float


@dataclass(frozen=True, slots=True)
class VisionConfig:
    detector: str
    minimum_face_size_px: int
    detection_scale_factor: float
    detection_min_neighbors: int


@dataclass(frozen=True, slots=True)
class FaceConfig:
    window_width: int
    window_height: int
    blink_interval_min_seconds: float
    blink_interval_max_seconds: float
    blink_duration_seconds: float


@dataclass(frozen=True, slots=True)
class ValeConfig:
    app: AppConfig
    serial: SerialConfig
    motion: MotionConfig
    vision: VisionConfig
    face: FaceConfig


def _axis(data: dict[str, Any]) -> AxisConfig:
    return AxisConfig(**data)


def load_config(path: str | Path) -> ValeConfig:
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    if not isinstance(raw, dict):
        raise ValueError("Configuration root must be a mapping")

    motion_raw = dict(raw["motion"])
    motion = MotionConfig(
        pan=_axis(dict(motion_raw.pop("pan"))),
        tilt=_axis(dict(motion_raw.pop("tilt"))),
        **motion_raw,
    )
    motion.validate()
    return ValeConfig(
        app=AppConfig(**raw["app"]),
        serial=SerialConfig(**raw["serial"]),
        motion=motion,
        vision=VisionConfig(**raw["vision"]),
        face=FaceConfig(**raw["face"]),
    )
