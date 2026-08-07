from __future__ import annotations

from dataclasses import dataclass
from math import hypot

from vale.perception.events import HumanEventBus
from vale.perception.history import HumanMotionHistory, direction_changes, joint_angle
from vale.perception.models import (
    ActivityState,
    GestureType,
    HumanEvent,
    HumanEventType,
    HumanObservation,
    HumanState,
    Landmark,
)


@dataclass(frozen=True, slots=True)
class InterpreterThresholds:
    posture_hold_seconds: float = 0.28
    walking_speed: float = 0.075
    moving_speed: float = 0.035
    approach_scale_rate: float = 0.07
    sudden_salience: float = 0.78
    hand_raise_margin: float = 0.045
    wave_window_seconds: float = 1.6
    wave_min_range: float = 0.075


class ActivityInterpreter:
    """Temporal, geometry-first activity interpreter with hysteresis."""

    def __init__(
        self,
        history: HumanMotionHistory,
        event_bus: HumanEventBus | None = None,
        thresholds: InterpreterThresholds | None = None,
    ) -> None:
        self.history = history
        self.events = event_bus or HumanEventBus()
        self.thresholds = thresholds or InterpreterThresholds()
        self.state = HumanState()
        self._person_present = False
        self._last_person_id = "person-unknown"
        self._posture = ActivityState.UNKNOWN
        self._posture_candidate = ActivityState.UNKNOWN
        self._candidate_since = 0.0
        self._last_gesture = GestureType.NONE

    def update(self, observation: HumanObservation | None, now: float) -> HumanState:
        if observation is None:
            if self._person_present and self.history.samples:
                last = self.history.samples[-1]
                if now - last.timestamp >= 0.85:
                    self._emit(now, self._last_person_id, HumanEventType.PERSON_LEFT, 0.9)
                    self._person_present = False
                    self.history.clear()
                    self._posture = ActivityState.UNKNOWN
                    self._posture_candidate = ActivityState.UNKNOWN
                    self._last_gesture = GestureType.NONE
            self.state = HumanState(
                ActivityState.UNKNOWN,
                GestureType.NONE,
                0.0,
                0.0,
                started_at=self.state.started_at,
                last_confirmed_at=now,
            )
            return self.state

        if not self._person_present:
            self._emit(
                now, observation.person_id, HumanEventType.PERSON_ENTERED, observation.confidence
            )
            self._person_present = True
        self._last_person_id = observation.person_id
        self.history.append(observation)
        features = self.history.features()
        posture = self._posture_for(observation)
        self._update_posture(posture, observation, now)
        gesture = self._gesture_for(observation)
        activity = self._locomotion_or_posture(observation, features.speed, features.scale_rate)
        if self._posture in {ActivityState.STANDING, ActivityState.SITTING} and activity in {
            ActivityState.STATIONARY,
            ActivityState.UNKNOWN,
        }:
            activity = self._posture
        if self._posture in {
            ActivityState.TRANSITION_TO_SIT,
            ActivityState.TRANSITION_TO_STAND,
        }:
            activity = self._posture

        if activity is ActivityState.WALKING and self.state.activity is not ActivityState.WALKING:
            self._emit(now, observation.person_id, HumanEventType.STARTED_WALKING, 0.75)
        elif self.state.activity is ActivityState.WALKING and activity is not ActivityState.WALKING:
            self._emit(now, observation.person_id, HumanEventType.STOPPED_WALKING, 0.72)
        if (
            activity is ActivityState.APPROACHING
            and self.state.activity is not ActivityState.APPROACHING
        ):
            self._emit(now, observation.person_id, HumanEventType.APPROACHING, 0.72)
        elif (
            activity is ActivityState.MOVING_AWAY
            and self.state.activity is not ActivityState.MOVING_AWAY
        ):
            self._emit(now, observation.person_id, HumanEventType.MOVING_AWAY, 0.72)
        if (
            features.motion_salience >= self.thresholds.sudden_salience
            and self.state.motion_salience < self.thresholds.sudden_salience
        ):
            self._emit(
                now,
                observation.person_id,
                HumanEventType.SUDDEN_MOVEMENT,
                features.motion_salience,
            )
        if gesture not in {GestureType.NONE, self._last_gesture}:
            self._emit(
                now,
                observation.person_id,
                HumanEventType.GESTURE,
                0.78,
                {"gesture": gesture.value},
            )
        self._last_gesture = gesture
        started = now if activity != self.state.activity else self.state.started_at
        self.state = HumanState(
            activity,
            gesture,
            max(0.0, min(1.0, observation.confidence)),
            features.motion_salience,
            features.velocity_x,
            features.velocity_y,
            started,
            now,
        )
        return self.state

    def reset(self) -> None:
        self.history.clear()
        self.events.clear()
        self.state = HumanState()
        self._person_present = False
        self._posture = ActivityState.UNKNOWN
        self._posture_candidate = ActivityState.UNKNOWN
        self._last_gesture = GestureType.NONE

    def _posture_for(self, observation: HumanObservation) -> ActivityState:
        left_knee = joint_angle(
            observation.point("left_hip"),
            observation.point("left_knee"),
            observation.point("left_ankle"),
        )
        right_knee = joint_angle(
            observation.point("right_hip"),
            observation.point("right_knee"),
            observation.point("right_ankle"),
        )
        left_hip = joint_angle(
            observation.point("left_shoulder"),
            observation.point("left_hip"),
            observation.point("left_knee"),
        )
        right_hip = joint_angle(
            observation.point("right_shoulder"),
            observation.point("right_hip"),
            observation.point("right_knee"),
        )
        knee = (left_knee + right_knee) / 2.0
        hip = (left_hip + right_hip) / 2.0
        hips = _midpoint(observation.point("left_hip"), observation.point("right_hip"))
        shoulders = _midpoint(
            observation.point("left_shoulder"), observation.point("right_shoulder")
        )
        ankles = _midpoint(observation.point("left_ankle"), observation.point("right_ankle"))
        vertical_leg = 1.0 if hips is None or ankles is None else abs(ankles.y - hips.y)
        torso = 0.0 if hips is None or shoulders is None else abs(hips.y - shoulders.y)
        if knee < 125.0 and (hip < 135.0 or vertical_leg < max(0.18, torso * 1.45)):
            return ActivityState.SITTING
        if knee > 145.0 and hip > 145.0:
            return ActivityState.STANDING
        if knee < 145.0:
            return ActivityState.CROUCHING
        return ActivityState.UNKNOWN

    def _update_posture(
        self,
        candidate: ActivityState,
        observation: HumanObservation,
        now: float,
    ) -> None:
        if candidate not in {ActivityState.STANDING, ActivityState.SITTING}:
            return
        if candidate != self._posture_candidate:
            self._posture_candidate = candidate
            self._candidate_since = now
            if self._posture is ActivityState.STANDING and candidate is ActivityState.SITTING:
                self._posture = ActivityState.TRANSITION_TO_SIT
                self._emit(
                    now,
                    observation.person_id,
                    HumanEventType.SIT_DOWN_STARTED,
                    observation.confidence,
                )
            elif self._posture is ActivityState.SITTING and candidate is ActivityState.STANDING:
                self._posture = ActivityState.TRANSITION_TO_STAND
                self._emit(
                    now,
                    observation.person_id,
                    HumanEventType.STAND_UP_STARTED,
                    observation.confidence,
                )
            return
        if now - self._candidate_since < self.thresholds.posture_hold_seconds:
            return
        previous = self._posture
        self._posture = candidate
        if candidate is ActivityState.SITTING and previous is ActivityState.TRANSITION_TO_SIT:
            self._emit(now, observation.person_id, HumanEventType.SAT_DOWN, observation.confidence)
        elif candidate is ActivityState.STANDING and previous is ActivityState.TRANSITION_TO_STAND:
            self._emit(now, observation.person_id, HumanEventType.STOOD_UP, observation.confidence)

    def _locomotion_or_posture(
        self,
        observation: HumanObservation,
        speed: float,
        scale_rate: float,
    ) -> ActivityState:
        if scale_rate >= self.thresholds.approach_scale_rate:
            return ActivityState.APPROACHING
        if scale_rate <= -self.thresholds.approach_scale_rate:
            return ActivityState.MOVING_AWAY
        if self._is_leaning(observation):
            return ActivityState.LEANING
        if speed >= self.thresholds.walking_speed and self._legs_alternate():
            return ActivityState.WALKING
        if speed >= self.thresholds.moving_speed:
            return ActivityState.MOVING
        return ActivityState.STATIONARY

    def _is_leaning(self, observation: HumanObservation) -> bool:
        shoulders = _midpoint(
            observation.point("left_shoulder"), observation.point("right_shoulder")
        )
        hips = _midpoint(observation.point("left_hip"), observation.point("right_hip"))
        if shoulders is None or hips is None:
            return False
        return abs(shoulders.x - hips.x) > max(0.045, observation.body_width * 0.16)

    def _legs_alternate(self) -> bool:
        recent = self.history.recent(1.2)
        if len(recent) < 4:
            return False
        left = [sample.point("left_ankle") for sample in recent]
        right = [sample.point("right_ankle") for sample in recent]
        pairs = [
            (a, b) for a, b in zip(left, right, strict=False) if a is not None and b is not None
        ]
        if len(pairs) < 4:
            return False
        relative = [a.x - b.x for a, b in pairs]
        return max(relative) - min(relative) > 0.035 or direction_changes(relative, 0.006) >= 1

    def _gesture_for(self, observation: HumanObservation) -> GestureType:
        left_wrist = observation.point("left_wrist")
        right_wrist = observation.point("right_wrist")
        left_shoulder = observation.point("left_shoulder")
        right_shoulder = observation.point("right_shoulder")
        left_raised = _raised(left_wrist, left_shoulder, self.thresholds.hand_raise_margin)
        right_raised = _raised(right_wrist, right_shoulder, self.thresholds.hand_raise_margin)
        if left_raised and self._is_wave("left_wrist"):
            return GestureType.WAVE_LEFT
        if right_raised and self._is_wave("right_wrist"):
            return GestureType.WAVE_RIGHT
        pointing = self._pointing(observation)
        if pointing is not GestureType.NONE:
            return pointing
        if left_raised and right_raised:
            return GestureType.BOTH_HANDS_RAISED
        if left_raised:
            return GestureType.LEFT_HAND_RAISED
        if right_raised:
            return GestureType.RIGHT_HAND_RAISED
        return GestureType.NONE

    def _is_wave(self, landmark_name: str) -> bool:
        recent = self.history.recent(self.thresholds.wave_window_seconds)
        values = [
            point.x for sample in recent if (point := sample.point(landmark_name)) is not None
        ]
        if len(values) < 5:
            return False
        return (
            max(values) - min(values) >= self.thresholds.wave_min_range
            and direction_changes(values) >= 2
        )

    @staticmethod
    def _pointing(observation: HumanObservation) -> GestureType:
        for hand in (observation.left_hand, observation.right_hand):
            if len(hand) < 21:
                continue
            wrist, index_mcp, index_tip = hand[0], hand[5], hand[8]
            extension = hypot(
                index_tip.x - index_mcp.x,
                index_tip.y - index_mcp.y,
                index_tip.z - index_mcp.z,
            )
            folded = (
                sum(
                    hypot(hand[tip].x - hand[pip].x, hand[tip].y - hand[pip].y)
                    for tip, pip in ((12, 10), (16, 14), (20, 18))
                )
                / 3.0
            )
            if extension < 0.045 or folded > extension * 0.9:
                continue
            dx = index_tip.x - wrist.x
            dy = index_tip.y - wrist.y
            dz = index_tip.z - wrist.z
            if abs(dz) > max(abs(dx), abs(dy)) * 0.7 and dz < 0:
                return GestureType.POINTING_FORWARD
            if abs(dx) > abs(dy) * 1.2:
                return GestureType.POINTING_LEFT if dx < 0 else GestureType.POINTING_RIGHT
            return GestureType.UNKNOWN_GESTURE
        return GestureType.NONE

    def _emit(
        self,
        now: float,
        person_id: str,
        event_type: HumanEventType,
        confidence: float,
        metadata: dict[str, str | float | bool] | None = None,
    ) -> None:
        self.events.publish(HumanEvent(now, person_id, event_type, confidence, metadata or {}))


def _midpoint(first: Landmark | None, second: Landmark | None) -> Landmark | None:
    if first is None or second is None:
        return None
    return Landmark(
        (first.x + second.x) / 2.0,
        (first.y + second.y) / 2.0,
        (first.z + second.z) / 2.0,
        min(first.visibility, second.visibility),
        min(first.presence, second.presence),
    )


def _raised(wrist: Landmark | None, shoulder: Landmark | None, margin: float) -> bool:
    return wrist is not None and shoulder is not None and wrist.y < shoulder.y - margin
