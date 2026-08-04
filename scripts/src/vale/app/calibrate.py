from __future__ import annotations

import argparse
import logging
from pathlib import Path

import cv2
import numpy as np

from vale.common.config import AxisConfig, SerialConfig, load_config
from vale.hardware.base import HeadController
from vale.hardware.serial_servo import SerialHeadController
from vale.hardware.simulated import SimulatedHeadController
from vale.motion.models import HeadPose


def _clamp(value: float, axis: AxisConfig) -> float:
    return max(axis.minimum_deg, min(axis.maximum_deg, value))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Safely calibrate VALE pan/tilt axes")
    parser.add_argument("--config", type=Path, default=Path("config/default.yaml"))
    parser.add_argument("--port", help="ESP32 serial port, e.g. COM4")
    parser.add_argument("--simulation", action="store_true")
    parser.add_argument("--step", type=float, default=1.0, help="Angle step in degrees")
    return parser


def _draw(pose: HeadPose, width: int = 640, height: int = 360) -> np.ndarray:
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    lines = [
        "VALE SAFE CALIBRATION",
        f"PAN  {pose.pan_deg:6.1f} deg",
        f"TILT {pose.tilt_deg:6.1f} deg",
        "Arrows: move | C: neutral | E: emergency stop | Q: quit",
    ]
    for index, line in enumerate(lines):
        cv2.putText(
            canvas,
            line,
            (28, 62 + index * 64),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72 if index else 0.9,
            (230, 230, 230),
            2,
            cv2.LINE_AA,
        )
    return canvas


def _build_controller(simulation: bool, config: SerialConfig) -> HeadController:
    if simulation:
        return SimulatedHeadController()
    return SerialHeadController(config)


def main() -> None:
    args = _parser().parse_args()
    logging.basicConfig(level=logging.INFO)
    config = load_config(args.config)
    serial_config = config.serial
    if args.port:
        from dataclasses import replace

        serial_config = replace(serial_config, port=args.port)

    controller = _build_controller(args.simulation, serial_config)
    pose = HeadPose(config.motion.pan.neutral_deg, config.motion.tilt.neutral_deg)
    controller.connect()
    controller.send_pose(pose)

    try:
        while True:
            cv2.imshow("VALE Calibration", _draw(pose))
            key = cv2.waitKeyEx(50)
            pan = pose.pan_deg
            tilt = pose.tilt_deg

            if key in (ord("q"), 27):
                break
            if key == ord("e"):
                controller.emergency_stop()
                continue
            if key == ord("c"):
                pan = config.motion.pan.neutral_deg
                tilt = config.motion.tilt.neutral_deg
            elif key in (2424832, 81):  # left
                pan -= args.step
            elif key in (2555904, 83):  # right
                pan += args.step
            elif key in (2490368, 82):  # up
                tilt -= args.step
            elif key in (2621440, 84):  # down
                tilt += args.step
            else:
                continue

            pose = HeadPose(
                _clamp(pan, config.motion.pan),
                _clamp(tilt, config.motion.tilt),
            )
            controller.send_pose(pose)
    finally:
        controller.emergency_stop()
        controller.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
