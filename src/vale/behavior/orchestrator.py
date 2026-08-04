from __future__ import annotations

import logging
import time

import cv2
import numpy as np

from vale.common.config import ValeConfig
from vale.face.display import RobotFaceDisplay
from vale.hardware.base import HeadController
from vale.motion.tracker import FaceTracker
from vale.motion.visualizer import MotionVisualizer
from vale.vision.camera import CameraSource, OfflineCameraSource
from vale.vision.face_detector import FaceDetection, build_face_detector


class ValeOrchestrator:
    def __init__(self, config: ValeConfig, controller: HeadController) -> None:
        self._config = config
        self._controller = controller
        source: int | str = (
            config.app.camera_index
            if config.app.video_path is None
            else config.app.video_path
        )
        self._camera: CameraSource | OfflineCameraSource = CameraSource(
            source,
            config.app.frame_width,
            config.app.frame_height,
        )
        self._detector = build_face_detector(config.vision)
        self._tracker = FaceTracker(config.motion)
        self._face = RobotFaceDisplay(config.face)
        self._motion_visualizer = MotionVisualizer(config.motion)
        self._logger = logging.getLogger(__name__)

    def run(self) -> None:
        self._controller.connect()
        try:
            self._camera.open()
        except RuntimeError as exc:
            if not self._config.app.simulation:
                raise
            self._logger.warning("%s; continuing with camera offline", exc)
            self._camera = OfflineCameraSource(
                self._config.app.frame_width,
                self._config.app.frame_height,
                str(exc),
            )
            self._camera.open()
        previous = time.monotonic()
        frame_interval = 1.0 / max(1, self._config.app.target_fps)
        self._logger.info("VALE MVP started. Press Q to quit, E for emergency stop.")
        try:
            while True:
                loop_started = time.monotonic()
                frame = self._camera.read()
                now = time.monotonic()
                dt = now - previous
                previous = now

                detection = self._detector.detect_largest(frame)
                observation = None if detection is None else detection.observation
                output = self._tracker.update(observation, now, dt)
                self._controller.send_pose(output.pose)

                self._face.update(
                    output.normalized_error_x,
                    output.normalized_error_y,
                    output.target_visible,
                )
                if self._config.app.show_robot_face:
                    self._face.render()
                if (
                    self._config.app.simulation
                    and self._config.app.show_motion_simulation
                ):
                    self._motion_visualizer.render(output.pose)

                if self._config.app.show_camera_preview:
                    self._draw_preview(frame, detection, output.pose.pan_deg, output.pose.tilt_deg)
                    cv2.imshow("VALE Camera", frame)

                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                if key == ord("e"):
                    self._controller.emergency_stop()
                    self._logger.warning("Emergency stop requested from keyboard")

                remaining = frame_interval - (time.monotonic() - loop_started)
                if remaining > 0:
                    time.sleep(remaining)
        finally:
            self._controller.emergency_stop()
            self._camera.close()
            self._controller.close()
            cv2.destroyAllWindows()

    @staticmethod
    def _draw_preview(
        frame: np.ndarray,
        detection: FaceDetection | None,
        pan: float,
        tilt: float,
    ) -> None:
        height, width = frame.shape[:2]
        cv2.line(frame, (width // 2, 0), (width // 2, height), (80, 80, 80), 1)
        cv2.line(frame, (0, height // 2), (width, height // 2), (80, 80, 80), 1)
        if detection is not None:
            cv2.rectangle(
                frame,
                (detection.x, detection.y),
                (detection.x + detection.width, detection.y + detection.height),
                (255, 255, 255),
                2,
            )
            cv2.putText(
                frame,
                detection.source,
                (detection.x, max(18, detection.y - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
        cv2.putText(
            frame,
            f"pan={pan:.1f} tilt={tilt:.1f}",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
