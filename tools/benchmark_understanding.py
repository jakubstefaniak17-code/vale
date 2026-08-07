from __future__ import annotations

import argparse
import json
import platform
import time
import tracemalloc
from pathlib import Path

from vale.perception.models import ActivityState, HumanObservation, HumanState, Landmark
from vale.understanding.action_provider import TemporalRuleActionProvider
from vale.understanding.semantic_vision import DisabledSemanticVisionProvider, SemanticVisionWorker
from vale.understanding.worker import UnderstandingPipeline


def observation(timestamp: float, x: float) -> HumanObservation:
    points = {
        "nose": Landmark(x, 0.13),
        "left_shoulder": Landmark(x - 0.08, 0.26),
        "right_shoulder": Landmark(x + 0.08, 0.26),
        "left_elbow": Landmark(x - 0.12, 0.43),
        "right_elbow": Landmark(x + 0.12, 0.43),
        "left_wrist": Landmark(x - 0.14, 0.58),
        "right_wrist": Landmark(x + 0.14, 0.58),
        "left_hip": Landmark(x - 0.05, 0.53),
        "right_hip": Landmark(x + 0.05, 0.53),
        "left_knee": Landmark(x - 0.05, 0.73),
        "right_knee": Landmark(x + 0.05, 0.73),
        "left_ankle": Landmark(x - 0.05, 0.94),
        "right_ankle": Landmark(x + 0.05, 0.94),
    }
    return HumanObservation("benchmark-person", timestamp, 0.95, x, 0.56, 0.45, 0.81, 0.81, points)


def benchmark(iterations: int) -> dict[str, float | int | str]:
    pipeline = UnderstandingPipeline(
        TemporalRuleActionProvider(),
        SemanticVisionWorker(DisabledSemanticVisionProvider()),
    )
    state = HumanState(activity=ActivityState.WALKING, confidence=0.92, motion_salience=0.4)
    tracemalloc.start()
    started = time.perf_counter()
    latencies: list[float] = []
    for index in range(iterations):
        timestamp = index / 12.0
        before = time.perf_counter()
        pipeline.update(observation(timestamp, 0.35 + (index % 25) * 0.002), state, timestamp)
        latencies.append((time.perf_counter() - before) * 1000.0)
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    pipeline.close()
    ordered = sorted(latencies)
    return {
        "python": platform.python_version(),
        "iterations": iterations,
        "updates_per_second": iterations / elapsed,
        "mean_latency_ms": sum(latencies) / len(latencies),
        "p95_latency_ms": ordered[int(len(ordered) * 0.95) - 1],
        "peak_traced_memory_mb": peak / (1024 * 1024),
        "backend": "temporal-rules-v1",
        "vlm": "disabled",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark VALE V2 understanding pipeline")
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = benchmark(max(10, args.iterations))
    payload = json.dumps(result, indent=2)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload + "\n", encoding="utf-8")
    print(payload)


if __name__ == "__main__":
    main()
