from __future__ import annotations

import time

import numpy as np

from tests.human_factory import human_observation
from vale.common.config import load_config
from vale.hardware.simulator import SimulatorActuator
from vale.motion.models import MotionCommand
from vale.perception.models import RawHumanDetection
from vale.perception.tracker import PersonTracker
from vale.perception.worker import HumanPerceptionWorker


class FakeProvider:
    name = "fake"
    available = True
    error = None
    last_pose_latency_ms = 4.0
    last_hand_latency_ms = 2.0

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.closed = False

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[RawHumanDetection, ...]:
        del frame
        if self.fail:
            raise RuntimeError("synthetic provider failure")
        observation = human_observation(timestamp)
        return (
            RawHumanDetection(
                timestamp,
                observation.confidence,
                observation.landmarks,
            ),
        )

    def close(self) -> None:
        self.closed = True


def _wait_for_snapshot(
    worker: HumanPerceptionWorker,
    expected_timestamp: float,
    timeout: float = 1.0,
) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if worker.snapshot().timestamp == expected_timestamp:
            return
        time.sleep(0.01)
    raise AssertionError("human perception worker did not produce a snapshot")


def test_person_tracker_keeps_session_id() -> None:
    tracker = PersonTracker()
    first_observation = human_observation(0.0)
    second_observation = human_observation(0.1, center_x=0.52)
    first = tracker.update(
        [RawHumanDetection(0.0, 0.9, first_observation.landmarks)],
        0.0,
    )
    second = tracker.update(
        [RawHumanDetection(0.1, 0.9, second_observation.landmarks)],
        0.1,
    )
    assert first is not None and second is not None
    assert first.person_id == second.person_id == "person-1"


def test_inference_worker_shutdown_and_privacy_clear() -> None:
    provider = FakeProvider()
    worker = HumanPerceptionWorker(provider, inference_hz=30)
    worker.start()
    worker.submit(np.zeros((24, 24, 3), dtype=np.uint8), 2.0)
    _wait_for_snapshot(worker, 2.0)
    assert worker.snapshot().observation is not None
    worker.set_enabled(False)
    assert worker.snapshot().observation is None
    assert not worker.snapshot().events
    worker.close()
    assert provider.closed
    assert not worker.running


def test_provider_exception_is_contained() -> None:
    worker = HumanPerceptionWorker(FakeProvider(fail=True), inference_hz=30)
    worker.start()
    worker.submit(np.zeros((24, 24, 3), dtype=np.uint8), 2.0)
    _wait_for_snapshot(worker, 2.0)
    assert worker.snapshot().observation is None
    assert "synthetic provider failure" in (worker.snapshot().error or "")
    worker.close()


def test_emergency_stop_dominates_ai_target() -> None:
    config = load_config("config/default.yaml")
    actuator = SimulatorActuator(config.motion)
    actuator.connect()
    command = MotionCommand(0.0, 125.0, 115.0, emergency_stop=True)
    state = actuator.set_pose(command, 0.1)
    assert not state.moving
    assert state.actual_pose.pan_deg == config.motion.pan.neutral_deg
    assert state.actual_pose.tilt_deg == config.motion.tilt.neutral_deg
    actuator.close()
