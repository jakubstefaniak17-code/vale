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
    # Calibrated against the official RoArm chain. Every pose keeps the display
    # above the VALE station instead of reusing the old CSS-arm angles.
    "REST": TargetPose(0, 0, 18, 38),
    "IDLE": TargetPose(0, -8, 25, 30),
    "ATTEND_USER": TargetPose(2, -15, 32, 23.5),
    "LISTEN": TargetPose(-2, -18, 38, 25.5),
    "THINK": TargetPose(-5, 0, 15, 42),
    "SPEAK": TargetPose(1, -12, 30, 26),
    "CURIOUS": TargetPose(-4, -22, 40, 27),
    "AMUSED": TargetPose(4, -8, 28, 25.5),
    "UNCERTAIN": TargetPose(-6, 4, 18, 43),
    "LEAN_IN": TargetPose(1, -25, 48, 22),
    "LEAN_BACK": TargetPose(-1, 12, 8, 55),
    "LOOK_ASIDE": TargetPose(-14, -5, 25, 40),
    "SLEEP": TargetPose(0, 55, 125, 11),
    "ERROR": TargetPose(0, 20, 25, 47),
}


def pose_library() -> dict[str, TargetPose]:
    """Return a copy of the hardware-calibrated semantic pose library."""

    return dict(_POSES)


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
