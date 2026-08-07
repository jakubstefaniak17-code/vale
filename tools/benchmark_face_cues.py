from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vale.scene.expressions import MediaPipeBlendshapeProvider  # noqa: E402


def main() -> None:
    provider = MediaPipeBlendshapeProvider(ROOT / "models/scene/face_landmarker.task")
    if not provider.available:
        raise SystemExit(f"provider unavailable: {provider.error}")
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    times: list[float] = []
    for index in range(35):
        started = time.perf_counter()
        provider.observe(frame, float(index))
        elapsed = (time.perf_counter() - started) * 1000.0
        if index >= 5:
            times.append(elapsed)
    provider.close()
    ordered = sorted(times)
    print(f"warm_iterations={len(times)}")
    print(f"mean_ms={statistics.fmean(times):.3f}")
    print(f"p95_ms={ordered[int(len(ordered) * 0.95)]:.3f}")
    print(f"throughput_fps={1000.0 / statistics.fmean(times):.2f}")


if __name__ == "__main__":
    main()
