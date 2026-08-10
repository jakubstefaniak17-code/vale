from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from vale.common.config import MotionConfig
from vale.motion.models import MotionState, TrackingMode
from vale.perception.models import ProviderMetrics
from vale.scene.local_ai_runtime import LocalAIStatus
from vale.scene.models import SceneSnapshot
from vale.understanding.models import (
    HumanUnderstandingState,
    SemanticHumanEvent,
    UnderstandingMetrics,
)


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
    NAME = "VALE Local AI & Social Presence Lab V3.1"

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
        understanding: HumanUnderstandingState | None = None,
        understanding_events: tuple[SemanticHumanEvent, ...] = (),
        understanding_metrics: UnderstandingMetrics | None = None,
        scene: SceneSnapshot | None = None,
        local_ai: LocalAIStatus | None = None,
    ) -> np.ndarray:
        provider_metrics = provider_metrics or ProviderMetrics()
        understanding = understanding or HumanUnderstandingState()
        understanding_metrics = understanding_metrics or UnderstandingMetrics()
        scene = scene or SceneSnapshot()
        local_ai = local_ai or LocalAIStatus()
        canvas = np.zeros((900, 1280, 3), dtype=np.uint8)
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
        ]
        for line in lines:
            cv2.putText(canvas, line, (18, y), 0, 0.55, (205, 210, 215), 1, cv2.LINE_AA)
            y += 27

        cv2.line(canvas, (10, 680), (1270, 680), (65, 72, 82), 1)
        cv2.putText(canvas, "HUMAN UNDERSTANDING", (18, 707), 0, 0.62, (90, 210, 245), 2)
        observed = f"{understanding.posture.value} / {understanding.locomotion.value}"
        semantic = understanding.semantic.action
        understanding_lines = [
            f"PERSON {understanding.person_id or '--'}  OBSERVED {observed}",
            (
                f"ACTION {understanding.primary_action.type.value}  "
                f"CONF {understanding.action_confidence:.2f}"
            ),
            f"INFERENCE {semantic}  CONF {understanding.semantic.confidence:.2f}",
            f"NOVELTY {understanding.novelty:.2f}  SOCIAL {understanding.social_salience:.2f}",
            (
                f"EPISODE {understanding.current_episode_id or '--'}  "
                f"ROUTINE {understanding.routine_candidate or '--'}"
            ),
            f"BEHAVIOR {understanding.behavior_intent.value}  LOOK {attention_target}",
            (
                f"UNDERSTANDING {understanding_metrics.action_latency_ms:.1f} ms  "
                f"VLM {understanding_metrics.semantic_latency_ms:.1f} ms  "
                f"UNKNOWN {understanding_metrics.unknown_ratio:.0%}  "
                f"SUPPRESS {understanding_metrics.reaction_suppression_rate:.0%}"
            ),
        ]
        uy = 733
        for line in understanding_lines:
            cv2.putText(canvas, line, (18, uy), 0, 0.46, (205, 215, 225), 1, cv2.LINE_AA)
            uy += 22

        cv2.putText(canvas, "LOCAL AI / SCENE", (790, 707), 0, 0.55, (150, 210, 245), 2)
        ey = 733
        scene_lines = [
            f"MODE {local_ai.mode.value}  MODEL {local_ai.active_model}",
            (
                f"GPU {local_ai.gpu_name[:18]}  VRAM "
                f"{local_ai.vram_used_mb}/{local_ai.vram_total_mb} MB"
            ),
            (
                f"QUEUE {local_ai.queue_length}  LAST {local_ai.last_inference} "
                f"{local_ai.last_latency_ms:.0f} ms"
            ),
            (
                f"{scene.provider_name}  OBJECTS {len(scene.objects)}  "
                f"NODES {len(scene.graph.nodes)}  EDGES {len(scene.graph.edges)}"
            ),
            (
                "INTERACTION --"
                if not scene.interactions
                else f"INTERACTION {scene.interactions[0].type.value} "
                f"{scene.interactions[0].object_id}"
            ),
            (
                "POINTING --"
                if not scene.pointing
                else "POINTING "
                f"{scene.pointing[0].target_object_id or scene.pointing[0].fallback_direction}"
            ),
            "CHANGE --" if not scene.changes else f"CHANGE {scene.changes[-1].description}",
            "CUE --" if not scene.expressions else f"CUE {scene.expressions[0].cue.value}",
            "AI ERROR --"
            if local_ai.last_error is None
            else f"AI ERROR {local_ai.last_error[:42]}",
        ]
        for label in scene_lines:
            cv2.putText(canvas, label, (790, ey), 0, 0.40, (190, 215, 205), 1, cv2.LINE_AA)
            ey += 19
        for event in understanding_events[-2:]:
            label = f"{event.timestamp:8.1f}  {event.type.value}  {event.confidence:.2f}"
            cv2.putText(canvas, label, (790, ey), 0, 0.42, (190, 205, 220), 1, cv2.LINE_AA)
            ey += 21

        cv2.putText(
            canvas,
            (
                "KEYS: V MODE R REC P PRIVACY  1 FACE 2 POSE 3 HANDS 4 OBJ "
                "5 DEPTH 6 SEG 7 REL 8 POINT 9 CUE N RATE E STOP Q"
            ),
            (18, 890),
            0,
            0.43,
            (170, 180, 190),
            1,
        )
        button_color = (30, 30, 210) if not emergency else (20, 20, 130)
        cv2.rectangle(canvas, (1040, 832), (1265, 892), button_color, -1)
        label = "EMERGENCY STOP" if not emergency else "STOPPED - E TO RESUME"
        cv2.putText(canvas, label, (1050, 869), 0, 0.50, (255, 255, 255), 2)
        return canvas

    def show(self, canvas: np.ndarray) -> int:
        cv2.imshow(self.NAME, canvas)
        return cv2.waitKey(1) & 0xFF

    def close(self) -> None:
        cv2.destroyAllWindows()

    def _mouse(self, event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and 1040 <= x <= 1265 and 832 <= y <= 892:
            self.emergency_clicked = True
