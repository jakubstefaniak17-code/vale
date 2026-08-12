from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from vale.embodiment.motion import TargetPose


class TurnPhase(StrEnum):
    OPEN = "OPEN"
    USER_SPEAKING = "USER_SPEAKING"
    VALE_LISTENING = "VALE_LISTENING"
    VALE_THINKING = "VALE_THINKING"
    VALE_SPEAKING = "VALE_SPEAKING"
    BARGE_IN = "BARGE_IN"
    PRIVACY = "PRIVACY"
    RECOVERY = "RECOVERY"


@dataclass(frozen=True, slots=True)
class FaceActionUnits:
    brow_inner_up: float = 0.0
    brow_outer_up_left: float = 0.0
    brow_outer_up_right: float = 0.0
    brow_down_left: float = 0.0
    brow_down_right: float = 0.0
    eye_open_left: float = 1.0
    eye_open_right: float = 1.0
    eye_squint_left: float = 0.0
    eye_squint_right: float = 0.0
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    speaking_energy: float = 0.0


@dataclass(frozen=True, slots=True)
class ExpressionPlan:
    body_pose: str = "IDLE"
    target_pose: TargetPose = field(default_factory=TargetPose)
    face_state: str = "NEUTRAL"
    action_units: FaceActionUnits = field(default_factory=FaceActionUnits)
    gaze_target: str = "NEUTRAL"
    motion_style: str = "CALM"
    turn_phase: TurnPhase = TurnPhase.OPEN
    transition_ms: int = 520
    hold_ms: int = 900
    interruptible: bool = True


_POSES: dict[str, TargetPose] = {
    "REST": TargetPose(0, -5, 18, 10),
    "IDLE": TargetPose(0, -11, 22, 8),
    "ATTEND_USER": TargetPose(2, -18, 31, 12),
    "LISTEN": TargetPose(-2, -20, 35, 15),
    "THINK": TargetPose(-5, -6, 27, 18),
    "SPEAK": TargetPose(1, -16, 28, 11),
    "CURIOUS": TargetPose(-4, -24, 39, 18),
    "AMUSED": TargetPose(4, -15, 25, 9),
    "UNCERTAIN": TargetPose(-6, -8, 20, 13),
    "LEAN_IN": TargetPose(1, -27, 43, 17),
    "LEAN_BACK": TargetPose(-1, 0, 12, 9),
    "LOOK_ASIDE": TargetPose(-11, -10, 25, 16),
    "SLEEP": TargetPose(0, 5, 8, 8),
    "ERROR": TargetPose(0, -3, 12, 11),
}


class ExpressionPlanner:
    """Maps one semantic decision to coordinated body, gaze, brows, lids and speech timing."""

    def plan(
        self,
        body_pose: str,
        face_state: str,
        motion_style: str,
        conversation_state: str,
        gaze_target: str = "NEUTRAL",
        gaze_x: float = 0.0,
        gaze_y: float = 0.0,
    ) -> ExpressionPlan:
        phase = {
            "LISTENING": TurnPhase.VALE_LISTENING,
            "TRANSCRIBING": TurnPhase.VALE_THINKING,
            "THINKING": TurnPhase.VALE_THINKING,
            "SPEAKING": TurnPhase.VALE_SPEAKING,
            "INTERRUPTED": TurnPhase.BARGE_IN,
            "PRIVACY": TurnPhase.PRIVACY,
            "ERROR": TurnPhase.RECOVERY,
        }.get(conversation_state, TurnPhase.OPEN)
        units = self._units(face_state, phase, gaze_x, gaze_y)
        return ExpressionPlan(
            body_pose=body_pose,
            target_pose=_POSES.get(body_pose, _POSES["IDLE"]),
            face_state=face_state,
            action_units=units,
            gaze_target=gaze_target,
            motion_style=motion_style,
            turn_phase=phase,
            transition_ms=360 if motion_style in {"ATTENTIVE", "PLAYFUL"} else 560,
            hold_ms=700 if phase is TurnPhase.VALE_SPEAKING else 1100,
            interruptible=phase not in {TurnPhase.PRIVACY, TurnPhase.RECOVERY},
        )

    @staticmethod
    def _units(state: str, phase: TurnPhase, gaze_x: float, gaze_y: float) -> FaceActionUnits:
        values: dict[str, dict[str, float]] = {
            "LISTENING": {"brow_inner_up": 0.16, "eye_open_left": 1.04, "eye_open_right": 1.04},
            "THINKING": {
                "brow_outer_up_left": 0.28,
                "brow_down_right": 0.12,
                "eye_squint_left": 0.08,
            },
            "SPEAKING": {"brow_inner_up": 0.08, "speaking_energy": 0.55},
            "INTERESTED": {
                "brow_inner_up": 0.22,
                "brow_outer_up_left": 0.12,
                "brow_outer_up_right": 0.12,
            },
            "UNCERTAIN": {
                "brow_outer_up_left": 0.30,
                "brow_down_right": 0.18,
                "eye_squint_right": 0.10,
            },
            "AMUSED": {
                "brow_outer_up_left": 0.15,
                "brow_outer_up_right": 0.10,
                "eye_squint_left": 0.18,
                "eye_squint_right": 0.18,
            },
            "REST": {"eye_open_left": 0.82, "eye_open_right": 0.82},
            "ERROR": {
                "brow_down_left": 0.28,
                "brow_down_right": 0.28,
                "eye_open_left": 0.76,
                "eye_open_right": 0.76,
            },
        }
        if phase is TurnPhase.BARGE_IN:
            values = {
                **values,
                state: {"brow_inner_up": 0.18, "eye_open_left": 1.08, "eye_open_right": 1.08},
            }
        return FaceActionUnits(gaze_x=gaze_x, gaze_y=gaze_y, **values.get(state, {}))
