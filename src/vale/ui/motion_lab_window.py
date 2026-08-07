from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from vale.common.config import MotionConfig
from vale.motion.models import MotionState, TrackingMode
from vale.perception.models import ProviderMetrics


@dataclass(frozen=True, slots=True)
class LiveTuning:
    deadzone_x: float
    deadzone_y: float
    gain_pan: float
    gain_tilt: float
    smoothing: float
    max_velocity: float
    max_acceleration: float
    neutral_delay: float


class MotionLabWindow:
    NAME = "VALE Human Perception Lab V1"

    def __init__(self, config: MotionConfig) -> None:
        self._defaults = config
        self.emergency_clicked = False
        cv2.namedWindow(self.NAME, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(self.NAME, 1280, 900)
        self._create_trackbars(config)
        cv2.setMouseCallback(self.NAME, self._mouse)

    def _create_trackbars(self, config: MotionConfig) -> None:
        def noop(_value: int) -> None:
            return None

        cv2.createTrackbar("Deadzone X %", self.NAME, round(config.dead_zone_x * 100), 40, noop)
        cv2.createTrackbar("Deadzone Y %", self.NAME, round(config.dead_zone_y * 100), 40, noop)
        cv2.createTrackbar("Gain PAN", self.NAME, round(config.pan.proportional_gain), 60, noop)
        cv2.createTrackbar("Gain TILT", self.NAME, round(config.tilt.proportional_gain), 60, noop)
        cv2.createTrackbar("Smoothing %", self.NAME, round(config.smoothing_alpha * 100), 100, noop)
        cv2.createTrackbar(
            "Max velocity",
            self.NAME,
            round(config.maximum_speed_deg_per_second),
            120,
            noop,
        )
        cv2.createTrackbar(
            "Max accel", self.NAME, round(config.maximum_acceleration_deg_per_second2), 300, noop
        )
        cv2.createTrackbar(
            "Neutral delay x10",
            self.NAME,
            round(config.neutral_return_delay_seconds * 10),
            100,
            noop,
        )

    def tuning(self) -> LiveTuning:
        def get(name: str) -> int:
            return cv2.getTrackbarPos(name, self.NAME)

        return LiveTuning(
            get("Deadzone X %") / 100.0,
            get("Deadzone Y %") / 100.0,
            max(1.0, float(get("Gain PAN"))),
            max(1.0, float(get("Gain TILT"))),
            max(0.01, get("Smoothing %") / 100.0),
            max(1.0, float(get("Max velocity"))),
            max(1.0, float(get("Max accel"))),
            get("Neutral delay x10") / 10.0,
        )

    def reset_defaults(self) -> None:
        values = {
            "Deadzone X %": round(self._defaults.dead_zone_x * 100),
            "Deadzone Y %": round(self._defaults.dead_zone_y * 100),
            "Gain PAN": round(self._defaults.pan.proportional_gain),
            "Gain TILT": round(self._defaults.tilt.proportional_gain),
            "Smoothing %": round(self._defaults.smoothing_alpha * 100),
            "Max velocity": round(self._defaults.maximum_speed_deg_per_second),
            "Max accel": round(self._defaults.maximum_acceleration_deg_per_second2),
            "Neutral delay x10": round(self._defaults.neutral_return_delay_seconds * 10),
        }
        for name, value in values.items():
            cv2.setTrackbarPos(name, self.NAME, value)

    def draw(
        self,
        camera: np.ndarray,
        twin: np.ndarray,
        motion: MotionState,
        mode: TrackingMode,
        system_state: str,
        attention_state: str,
        target_xy: tuple[float, float] | None,
        recording: bool,
        camera_active: bool,
        emergency: bool,
        human_activity: str = "UNKNOWN",
        gesture: str = "NONE",
        attention_target: str = "NONE",
        provider_metrics: ProviderMetrics | None = None,
        provider_status: str = "POSE OFF",
    ) -> np.ndarray:
        provider_metrics = provider_metrics or ProviderMetrics()
        canvas = np.zeros((760, 1280, 3), dtype=np.uint8)
        canvas[:] = (20, 23, 28)
        camera_view = cv2.resize(camera, (720, 500))
        twin_view = cv2.resize(twin, (540, 500))
        canvas[35:535, 10:730] = camera_view
        canvas[35:535, 735:1275] = twin_view
        cv2.putText(canvas, "CAMERA / PERCEPTION", (12, 26), 0, 0.65, (210, 220, 230), 2)
        cv2.putText(canvas, "DIGITAL TWIN", (738, 26), 0, 0.65, (210, 220, 230), 2)
        camera_label = "CAMERA ACTIVE" if camera_active else "CAMERA OFF"
        color = (80, 220, 100) if camera_active else (80, 80, 230)
        cv2.putText(canvas, camera_label, (25, 70), 0, 0.62, color, 2)

        y = 558
        target = "--/--" if target_xy is None else f"{target_xy[0]:+.3f}/{target_xy[1]:+.3f}"
        lines = [
            f"MODE {mode.value}    SYSTEM {system_state}    ATTENTION {attention_state}",
            (
                f"HUMAN {human_activity}    GESTURE {gesture}    "
                f"LOOK {attention_target}    {provider_status}"
            ),
            (
                f"TARGET {target}    DESIRED "
                f"{motion.desired_pose.pan_deg:.2f}/{motion.desired_pose.tilt_deg:.2f}"
            ),
            (
                f"ACTUAL {motion.actual_pose.pan_deg:.2f}/{motion.actual_pose.tilt_deg:.2f} "
                f"   VELOCITY {motion.velocity.pan_deg_s:+.2f}/"
                f"{motion.velocity.tilt_deg_s:+.2f}"
            ),
            (
                f"ACCEL {motion.acceleration.pan_deg_s2:+.1f}/"
                f"{motion.acceleration.tilt_deg_s2:+.1f}    "
                f"CAM {provider_metrics.camera_fps:.1f}  POSE {provider_metrics.pose_fps:.1f} FPS "
                f"P/H {provider_metrics.pose_latency_ms:.0f}/"
                f"{provider_metrics.hand_latency_ms:.0f} ms "
                f"PIPE {provider_metrics.pipeline_latency_ms:.0f} ms "
                f"DROP {provider_metrics.dropped_frames}  "
                f"REC {'ON' if recording else 'OFF'}"
            ),
            (
                "KEYS: V RAW/VALE  R RECORD  S SAVE PROFILE  D DEFAULTS  "
                "P PRIVACY  1 FACE  2 POSE  3 HANDS  4 EVENTS  E STOP  Q QUIT"
            ),
        ]
        for line in lines:
            cv2.putText(canvas, line, (18, y), 0, 0.55, (205, 210, 215), 1, cv2.LINE_AA)
            y += 27
        button_color = (30, 30, 210) if not emergency else (20, 20, 130)
        cv2.rectangle(canvas, (1030, 690), (1265, 750), button_color, -1)
        label = "EMERGENCY STOP" if not emergency else "STOPPED - E TO RESUME"
        cv2.putText(canvas, label, (1043, 727), 0, 0.53, (255, 255, 255), 2)
        return canvas

    def show(self, canvas: np.ndarray) -> int:
        cv2.imshow(self.NAME, canvas)
        return cv2.waitKey(1) & 0xFF

    def close(self) -> None:
        cv2.destroyAllWindows()

    def _mouse(self, event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and 1030 <= x <= 1265 and 690 <= y <= 750:
            self.emergency_clicked = True
