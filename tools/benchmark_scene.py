from __future__ import annotations

import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vale.scene.graph import SceneGraphBuilder  # noqa: E402
from vale.scene.models import BoundingBox, ObjectDetection  # noqa: E402
from vale.scene.providers import ApproximateRelativeDepthProvider  # noqa: E402
from vale.scene.tracking import ObjectTracker  # noqa: E402


def main() -> None:
    tracker = ObjectTracker(confirmation_frames=1)
    depth = ApproximateRelativeDepthProvider()
    graph = SceneGraphBuilder()
    frame = __import__("numpy").zeros((480, 640, 3), dtype="uint8")
    times: list[float] = []
    tracemalloc.start()
    for index in range(1500):
        timestamp = index / 10.0
        detections = tuple(
            ObjectDetection(
                timestamp,
                ("cup", "book", "laptop", "chair")[item % 4],
                0.85,
                BoundingBox(0.03 + (item % 8) * 0.11, 0.1 + (item // 8) * 0.35, 0.08, 0.18),
                "benchmark",
            )
            for item in range(16)
        )
        started = time.perf_counter()
        enriched = depth.classify(frame, detections)
        objects = tracker.update(enriched, timestamp)
        graph.build(objects, timestamp, ("person-1",))
        times.append((time.perf_counter() - started) * 1000.0)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ordered = sorted(times)
    p95 = ordered[int(len(ordered) * 0.95)]
    print(f"iterations={len(times)} objects=16")
    print(f"mean_ms={statistics.fmean(times):.3f} p95_ms={p95:.3f}")
    print(f"updates_per_second={1000.0 / statistics.fmean(times):.1f}")
    print(f"peak_traced_mb={peak / 1024 / 1024:.3f}")


if __name__ == "__main__":
    main()
