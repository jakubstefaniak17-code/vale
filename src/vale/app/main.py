from __future__ import annotations

import argparse
import logging
from dataclasses import replace
from pathlib import Path

from vale.behavior.orchestrator import ValeOrchestrator
from vale.common.config import load_config
from vale.hardware.serial_servo import SerialHeadController
from vale.hardware.simulated import SimulatedHeadController
from vale.vision.camera_selection import read_camera_index


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VALE desktop robot MVP")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/default.yaml"),
        help="Path to YAML configuration file",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--simulation", action="store_true", help="Force simulation mode")
    mode.add_argument("--hardware", action="store_true", help="Force ESP32 serial mode")
    parser.add_argument("--port", help="Override serial port, e.g. COM4")
    parser.add_argument("--camera", type=int, help="Override camera index")
    parser.add_argument("--video", help="Use a video file instead of a camera")
    parser.add_argument("--debug", action="store_true")
    return parser


def main() -> None:
    args = _parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config(args.config)

    simulation = config.app.simulation
    if args.simulation:
        simulation = True
    if args.hardware:
        simulation = False

    saved_camera_index = read_camera_index()
    if args.camera is not None:
        selected_camera_index = args.camera
    elif saved_camera_index is not None:
        selected_camera_index = saved_camera_index
    else:
        selected_camera_index = config.app.camera_index
    app = replace(
        config.app,
        simulation=simulation,
        camera_index=selected_camera_index,
        video_path=config.app.video_path if args.video is None else args.video,
    )
    serial = replace(config.serial, port=config.serial.port if args.port is None else args.port)
    config = replace(config, app=app, serial=serial)

    controller = (
        SimulatedHeadController() if simulation else SerialHeadController(config.serial)
    )
    ValeOrchestrator(config, controller).run()


if __name__ == "__main__":
    main()
