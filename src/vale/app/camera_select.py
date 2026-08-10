from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

from vale.common.config import load_config
from vale.vision.camera import CameraSource
from vale.vision.camera_selection import (
    DEFAULT_CAMERA_SELECTION_PATH,
    read_camera_index,
    save_camera_index,
)

_WINDOW_NAME = "VALE Camera Selector"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Select the camera used by VALE")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/default.yaml"),
        help="Path to YAML configuration file",
    )
    parser.add_argument(
        "--selection-file",
        type=Path,
        default=DEFAULT_CAMERA_SELECTION_PATH,
        help="Local file used to remember the selected camera index",
    )
    parser.add_argument(
        "--max-index",
        type=int,
        default=5,
        help="Highest camera index to probe",
    )
    return parser


def _draw_instructions(frame: np.ndarray, index: int, backend: str | None) -> None:
    backend_text = backend or "unknown backend"
    lines = (
        f"Camera index {index} ({backend_text})",
        "ENTER / Y: use this camera",
        "SPACE / N: show next camera",
        "Q / ESC: cancel",
    )
    for line_number, line in enumerate(lines):
        cv2.putText(
            frame,
            line,
            (18, 30 + line_number * 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.58,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )


def select_camera(
    config_path: Path,
    selection_path: Path,
    maximum_index: int,
) -> int | None:
    config = load_config(config_path)
    preferred = read_camera_index(selection_path)
    if preferred is None:
        preferred = config.app.camera_index

    candidates = list(range(maximum_index + 1))
    if preferred in candidates:
        candidates.remove(preferred)
        candidates.insert(0, preferred)

    found_any = False
    for index in candidates:
        source = CameraSource(index, config.app.frame_width, config.app.frame_height)
        try:
            source.open()
        except RuntimeError:
            continue

        found_any = True
        try:
            while True:
                frame = source.read()
                _draw_instructions(frame, index, source.backend_name)
                cv2.imshow(_WINDOW_NAME, frame)
                key = cv2.waitKeyEx(20)
                if key in (13, ord("y"), ord("Y")):
                    save_camera_index(index, selection_path)
                    return index
                if key in (32, ord("n"), ord("N")):
                    break
                if key in (27, ord("q"), ord("Q")):
                    return None
        finally:
            source.close()
            cv2.destroyWindow(_WINDOW_NAME)

    if not found_any:
        raise RuntimeError(
            "No camera could be opened. Close other apps using the camera and try again."
        )
    return None


def main() -> None:
    args = _parser().parse_args()
    if args.max_index < 0:
        raise SystemExit("--max-index must not be negative")
    try:
        selected = select_camera(args.config, args.selection_file, args.max_index)
    except Exception as exc:
        print(f"VALE CAMERA SELECTION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    finally:
        cv2.destroyAllWindows()

    if selected is None:
        print("Camera selection cancelled. The existing setting was not changed.")
    else:
        print(f"Camera index {selected} saved locally in {args.selection_file}.")
        print("Uruchom 2_URUCHOM_VALE.bat, aby uzyc wybranej kamery.")


if __name__ == "__main__":
    main()
