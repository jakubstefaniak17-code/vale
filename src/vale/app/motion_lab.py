from __future__ import annotations

import argparse
import logging
import time
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import yaml

from vale.attention.controller import AttentionController
from vale.behavior.states import SystemState
from vale.common.config import MotionConfig, ValeConfig, load_config
from vale.face.display import RobotFaceDisplay
from vale.face.gaze import EyeHeadCoordinator
from vale.hardware.simulator import SimulatorActuator
from vale.motion.models import FaceObservation, MotionCommand, MotionState, TrackingMode
from vale.motion.tracking_controller import HeadTrackingController
from vale.motion.visualizer import MotionVisualizer
from vale.telemetry.metrics import calculate_metrics
from vale.telemetry.recorder import TelemetryRecorder, TelemetrySample
from vale.ui.motion_lab_window import LiveTuning, MotionLabWindow
from vale.vision.camera import CameraSource
from vale.vision.camera_selection import read_camera_index
from vale.vision.face_detector import FaceDetection, build_face_detector
from vale.vision.worker import CameraVisionWorker

_LOGGER = logging.getLogger(__name__)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VALE Motion & Perception Lab V0")
    parser.add_argument("--config", type=Path, default=Path("config/default.yaml"))
    parser.add_argument("--camera", type=int)
    parser.add_argument("--video", type=str)
    parser.add_argument("--debug", action="store_true")
    return parser


def _motion_from_tuning(base: MotionConfig, tuning: LiveTuning) -> MotionConfig:
    return replace(
        base,
        pan=replace(base.pan, proportional_gain=tuning.gain_pan),
        tilt=replace(base.tilt, proportional_gain=tuning.gain_tilt),
        dead_zone_x=tuning.deadzone_x,
        dead_zone_y=tuning.deadzone_y,
        smoothing_alpha=tuning.smoothing,
        maximum_speed_deg_per_second=tuning.max_velocity,
        maximum_acceleration_deg_per_second2=tuning.max_acceleration,
        neutral_return_delay_seconds=tuning.neutral_delay,
    )


def _save_profile(path: Path, tuning: LiveTuning) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "motion": {
            "dead_zone_x": tuning.deadzone_x,
            "dead_zone_y": tuning.deadzone_y,
            "smoothing_alpha": tuning.smoothing,
            "maximum_speed_deg_per_second": tuning.max_velocity,
            "maximum_acceleration_deg_per_second2": tuning.max_acceleration,
            "neutral_return_delay_seconds": tuning.neutral_delay,
            "pan": {"proportional_gain": tuning.gain_pan},
            "tilt": {"proportional_gain": tuning.gain_tilt},
        }
    }
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)


def _camera_panel(
    frame: np.ndarray | None,
    detection: FaceDetection | None,
    motion: MotionConfig,
    state: str,
) -> np.ndarray:
    if frame is None:
        panel = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(panel, "CAMERA OFF / UNAVAILABLE", (80, 240), 0, 0.8, (100, 100, 230), 2)
        return panel
    panel = frame.copy()
    height, width = panel.shape[:2]
    cx, cy = width // 2, height // 2
    dx, dy = int(width * motion.dead_zone_x / 2), int(height * motion.dead_zone_y / 2)
    cv2.rectangle(panel, (cx - dx, cy - dy), (cx + dx, cy + dy), (80, 200, 210), 2)
    cv2.drawMarker(panel, (cx, cy), (160, 160, 160), cv2.MARKER_CROSS, 18, 1)
    if detection is not None:
        tx = detection.x + detection.width // 2
        ty = detection.y + detection.height // 2
        cv2.rectangle(
            panel,
            (detection.x, detection.y),
            (detection.x + detection.width, detection.y + detection.height),
            (80, 230, 120),
            2,
        )
        cv2.drawMarker(panel, (tx, ty), (80, 230, 120), cv2.MARKER_CROSS, 16, 2)
        cv2.arrowedLine(panel, (cx, cy), (tx, ty), (80, 180, 250), 2, tipLength=0.08)
        obs = detection.observation
        cv2.putText(
            panel,
            f"error x={obs.center_x_normalized:+.3f} y={obs.center_y_normalized:+.3f}",
            (16, height - 18),
            0,
            0.55,
            (235, 235, 235),
            2,
        )
    cv2.putText(panel, state, (16, 32), 0, 0.7, (80, 220, 250), 2)
    return panel


class MotionLab:
    def __init__(self, config: ValeConfig, camera_index: int, video: str | None) -> None:
        self.config = config
        self.source: int | str = camera_index if video is None else video
        self.detector = build_face_detector(config.vision)
        self.worker = self._new_worker()
        self.attention = AttentionController(
            config.attention.stability_delay_seconds,
            config.attention.head_move_threshold,
            config.attention.head_release_threshold,
            config.motion.lost_target_hold_seconds,
            config.attention.minimum_move_interval_seconds,
        )
        self.tracker = HeadTrackingController(config.motion)
        self.actuator = SimulatorActuator(config.motion)
        self.face = RobotFaceDisplay(config.face)
        self.gaze = EyeHeadCoordinator(config.attention.eye_head_coordination)
        self.twin = MotionVisualizer(config.motion, width=540, height=500)
        self.window = MotionLabWindow(config.motion)
        self.recorder = TelemetryRecorder(config.telemetry.directory)
        self.samples: list[TelemetrySample] = []
        self.mode = TrackingMode.VALE
        self.system_state = SystemState.STARTING
        self.emergency = False
        self.privacy = False
        self.last_seen_at: float | None = None

    def _new_worker(self) -> CameraVisionWorker:
        camera = CameraSource(
            self.source, self.config.app.frame_width, self.config.app.frame_height
        )
        return CameraVisionWorker(camera, self.detector)

    def run(self) -> None:
        self.actuator.connect()
        self.worker.start()
        previous = time.monotonic()
        last_telemetry = 0.0
        motion = self.actuator.planner.update(self.tracker.desired_pose, 0.02)
        try:
            while True:
                now = time.monotonic()
                dt = max(0.001, min(0.1, now - previous))
                previous = now
                snapshot = self.worker.snapshot()
                detection = None if self.privacy else snapshot.detection
                observation = self._observation(detection, now)
                if observation is not None:
                    self.last_seen_at = now
                decision = self.attention.update(observation, now, self.mode)

                tuned = _motion_from_tuning(self.config.motion, self.window.tuning())
                self.tracker.config = tuned
                self.actuator.planner.config = tuned
                desired, error_x, error_y = self.tracker.update(
                    decision.observation,
                    decision.should_move_head,
                    self.mode,
                )
                returning = False
                if observation is None and self.last_seen_at is not None:
                    absence = now - self.last_seen_at
                    if absence >= tuned.neutral_return_delay_seconds:
                        desired = self.tracker.neutral()
                        returning = True

                self.system_state = self._state(
                    snapshot.camera_active, observation, decision.state, returning
                )
                command = MotionCommand(now, desired.pan_deg, desired.tilt_deg, self.emergency)
                motion = self.actuator.set_pose(command, dt)
                gaze = self.gaze.update(error_x, error_y, motion.moving)
                self.face.update(gaze.x, gaze.y, observation is not None)
                face_frame = self.face.draw(now)
                twin_frame = self.twin.draw(motion.actual_pose, motion.desired_pose, face_frame)
                panel = _camera_panel(
                    None if self.privacy else snapshot.frame,
                    detection,
                    tuned,
                    decision.state,
                )
                target_xy = (
                    None
                    if observation is None
                    else (
                        observation.center_x_normalized,
                        observation.center_y_normalized,
                    )
                )
                if (
                    self.recorder.recording
                    and now - last_telemetry >= 1.0 / self.config.telemetry.rate_hz
                ):
                    sample = self._sample(now, observation, decision.state, motion, tuned)
                    self.recorder.append(sample)
                    self.samples.append(sample)
                    last_telemetry = now
                canvas = self.window.draw(
                    panel,
                    twin_frame,
                    motion,
                    self.mode,
                    self.system_state.value,
                    decision.state,
                    target_xy,
                    self.recorder.recording,
                    snapshot.camera_active and not self.privacy,
                    self.emergency,
                )
                key = self.window.show(canvas)
                if self.window.emergency_clicked:
                    self.window.emergency_clicked = False
                    key = ord("e")
                if key in (ord("q"), 27):
                    break
                self._handle_key(key)
                remaining = 1.0 / 50.0 - (time.monotonic() - now)
                if remaining > 0:
                    time.sleep(remaining)
        finally:
            self.recorder.stop()
            self.actuator.close()
            self.worker.close()
            self.window.close()

    def _state(
        self,
        camera_active: bool,
        observation: FaceObservation | None,
        attention_state: str,
        returning: bool,
    ) -> SystemState:
        if self.emergency:
            return SystemState.EMERGENCY_STOP
        if self.privacy:
            return SystemState.PRIVACY
        if not camera_active:
            return SystemState.CAMERA_ERROR
        if returning:
            return SystemState.RETURNING_TO_NEUTRAL
        if observation is None:
            return SystemState.TARGET_LOST if self.last_seen_at is not None else SystemState.IDLE
        if attention_state == "ACQUIRING":
            return SystemState.TARGET_DETECTED
        return SystemState.TRACKING

    @staticmethod
    def _observation(detection: FaceDetection | None, now: float) -> FaceObservation | None:
        if detection is None:
            return None
        obs = detection.observation
        size = min(1.0, (detection.width * detection.height) / (640.0 * 480.0))
        return replace(obs, face_size_normalized=size, timestamp=now)

    def _sample(
        self,
        now: float,
        observation: FaceObservation | None,
        attention_state: str,
        motion: MotionState,
        tuned: MotionConfig,
    ) -> TelemetrySample:
        x = None if observation is None else observation.center_x_normalized
        y = None if observation is None else observation.center_y_normalized
        return TelemetrySample(
            now,
            x,
            y,
            0.0 if observation is None else observation.face_size_normalized,
            self.system_state.value,
            attention_state,
            motion.desired_pose.pan_deg,
            motion.desired_pose.tilt_deg,
            motion.actual_pose.pan_deg,
            motion.actual_pose.tilt_deg,
            motion.velocity.pan_deg_s,
            motion.velocity.tilt_deg_s,
            motion.acceleration.pan_deg_s2,
            motion.acceleration.tilt_deg_s2,
            x is not None
            and y is not None
            and abs(x) <= tuned.dead_zone_x
            and abs(y) <= tuned.dead_zone_y,
        )

    def _handle_key(self, key: int) -> None:
        if key == ord("v"):
            self.mode = TrackingMode.RAW if self.mode is TrackingMode.VALE else TrackingMode.VALE
        elif key == ord("r"):
            if self.recorder.recording:
                path = self.recorder.stop()
                metrics = calculate_metrics(self.samples)
                _LOGGER.info("Recorded %s; metrics=%s", path, metrics)
            else:
                self.samples.clear()
                _LOGGER.info("Recording %s", self.recorder.start())
        elif key == ord("s"):
            _save_profile(Path("config/profiles/desk.yaml"), self.window.tuning())
            _LOGGER.info("Saved config/profiles/desk.yaml")
        elif key == ord("d"):
            self.window.reset_defaults()
        elif key == ord("e"):
            self.emergency = not self.emergency
            if self.emergency:
                self.actuator.stop()
            else:
                self.actuator.resume()
        elif key == ord("p"):
            self.privacy = not self.privacy
            if self.privacy:
                self.worker.close()
            else:
                self.worker = self._new_worker()
                self.worker.start()


def main() -> None:
    args = _parser().parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = load_config(args.config)
    saved = read_camera_index()
    camera_index = args.camera if args.camera is not None else saved
    if camera_index is None:
        camera_index = config.app.camera_index
    MotionLab(config, camera_index, args.video).run()


if __name__ == "__main__":
    main()
