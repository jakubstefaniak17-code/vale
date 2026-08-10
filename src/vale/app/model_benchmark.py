from __future__ import annotations

import argparse
import statistics
import time
from pathlib import Path

import cv2
import numpy as np

from vale.scene.local_ai import DepthAnythingV2Provider, GroundingDINOProvider, ObjectQuery
from vale.vision.camera_selection import read_camera_index


def _capture(camera_index: int) -> np.ndarray:
    camera = cv2.VideoCapture(camera_index, cv2.CAP_DSHOW)
    try:
        for _ in range(20):
            ok, frame = camera.read()
            if ok:
                return frame
            time.sleep(0.05)
    finally:
        camera.release()
    raise RuntimeError(f"camera {camera_index} did not return a frame")


def _summary(values: list[float]) -> str:
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, round((len(ordered) - 1) * 0.95))]
    return f"mean={statistics.fmean(values):.1f} ms p95={p95:.1f} ms"


def main() -> None:
    parser = argparse.ArgumentParser(description="Sequential VALE local model benchmark")
    parser.add_argument("--camera", type=int)
    parser.add_argument("--runs", type=int, default=4)
    args = parser.parse_args()
    selected = read_camera_index() if args.camera is None else args.camera
    frame = _capture(0 if selected is None else selected)

    depth = DepthAnythingV2Provider(Path("models/local_ai/depth-anything-v2-small"))
    depth_times: list[float] = []
    for _ in range(args.runs):
        depth.infer(frame, time.monotonic())
        depth_times.append(depth.metrics.latency_ms)
    print(
        f"Depth Anything warm: {_summary(depth_times[1:])}; VRAM={depth.metrics.actual_vram_mb} MB"
    )
    depth.close()

    grounding = GroundingDINOProvider(Path("models/local_ai/grounding-dino-tiny"))
    query = ObjectQuery(("person", "cup", "bottle", "laptop", "chair"))
    grounding_times: list[float] = []
    for _ in range(args.runs):
        detections = grounding.query(frame, query, time.monotonic())
        grounding_times.append(grounding.metrics.latency_ms)
    labels = ", ".join(f"{item.label}:{item.confidence:.2f}" for item in detections)
    print(
        f"Grounding DINO warm: {_summary(grounding_times[1:])}; "
        f"VRAM={grounding.metrics.actual_vram_mb} MB; {labels}"
    )
    grounding.close()


if __name__ == "__main__":
    main()
