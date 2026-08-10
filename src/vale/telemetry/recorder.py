from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO


@dataclass(frozen=True, slots=True)
class TelemetrySample:
    timestamp: float
    target_x: float | None
    target_y: float | None
    face_size: float
    tracking_state: str
    attention_state: str
    desired_pan: float
    desired_tilt: float
    actual_pan: float
    actual_tilt: float
    pan_velocity: float
    tilt_velocity: float
    pan_acceleration: float
    tilt_acceleration: float
    in_deadzone: bool
    person_visible: bool = False
    person_id: str = ""
    activity_state: str = "UNKNOWN"
    gesture: str = "NONE"
    body_center_x: float | None = None
    body_center_y: float | None = None
    body_scale: float = 0.0
    body_velocity_x: float = 0.0
    body_velocity_y: float = 0.0
    motion_salience: float = 0.0
    attention_target: str = "NONE"
    attention_target_x: float | None = None
    attention_target_y: float | None = None
    pose_confidence: float = 0.0
    primary_action: str = "UNKNOWN"
    action_confidence: float = 0.0
    semantic_action: str = "UNKNOWN"
    semantic_confidence: float = 0.0
    novelty: float = 0.0
    social_salience: float = 0.0
    behavior_intent: str = "IGNORE"
    episode_id: str = ""
    routine_candidate: str = ""
    action_inference_latency_ms: float = 0.0
    semantic_inference_latency_ms: float = 0.0
    understanding_pipeline_latency_ms: float = 0.0
    scene_object_count: int = 0
    scene_relation_count: int = 0
    scene_interaction: str = ""
    pointing_target: str = ""
    expression_cue: str = ""
    scene_change: str = ""
    conversation_state: str = "IDLE"
    conversation_latency_ms: float = 0.0
    stt_latency_ms: float = 0.0
    tts_latency_ms: float = 0.0
    conversation_reaction: str = "NO_REACTION"
    memory_retrieved_count: int = 0
    memory_written_count: int = 0


class TelemetryRecorder:
    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory)
        self.path: Path | None = None
        self._handle: TextIO | None = None
        self._writer: csv.DictWriter[str] | None = None

    @property
    def recording(self) -> bool:
        return self._handle is not None

    def start(self) -> Path:
        if self.recording:
            assert self.path is not None
            return self.path
        self.directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.path = self.directory / f"motion-lab-{stamp}.csv"
        self._handle = self.path.open("w", newline="", encoding="utf-8")
        names = list(TelemetrySample.__dataclass_fields__)
        self._writer = csv.DictWriter(self._handle, fieldnames=names)
        self._writer.writeheader()
        return self.path

    def append(self, sample: TelemetrySample) -> None:
        if self._writer is not None:
            self._writer.writerow(asdict(sample))

    def stop(self) -> Path | None:
        path = self.path
        if self._handle is not None:
            self._handle.close()
        self._handle = None
        self._writer = None
        return path
