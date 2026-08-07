from __future__ import annotations

from dataclasses import dataclass

from vale.motion.models import FaceObservation, TrackingMode


@dataclass(frozen=True, slots=True)
class AttentionDecision:
    observation: FaceObservation | None
    state: str
    should_move_head: bool
    stable_for_s: float


class AttentionController:
    """Separates seeing a target from deciding to move the head."""

    def __init__(
        self,
        stability_delay_s: float = 0.22,
        head_threshold: float = 0.18,
        head_release_threshold: float = 0.10,
        lost_timeout_s: float = 0.8,
        minimum_move_interval_s: float = 0.35,
    ) -> None:
        self.stability_delay_s = stability_delay_s
        self.head_threshold = head_threshold
        self.head_release_threshold = head_release_threshold
        self.lost_timeout_s = lost_timeout_s
        self.minimum_move_interval_s = minimum_move_interval_s
        self._detected_since: float | None = None
        self._last_seen_at: float | None = None
        self._last_move_at = float("-inf")
        self._head_engaged = False

    def update(
        self,
        observation: FaceObservation | None,
        now: float,
        mode: TrackingMode,
    ) -> AttentionDecision:
        if observation is None:
            self._detected_since = None
            self._head_engaged = False
            if self._last_seen_at is None:
                return AttentionDecision(None, "SEARCHING", False, 0.0)
            age = now - self._last_seen_at
            state = "LOST" if age >= self.lost_timeout_s else "HOLD"
            return AttentionDecision(None, state, False, 0.0)

        self._last_seen_at = now
        if self._detected_since is None:
            self._detected_since = now
        stable_for = max(0.0, now - self._detected_since)
        magnitude = max(
            abs(observation.center_x_normalized),
            abs(observation.center_y_normalized),
        )

        if mode is TrackingMode.RAW:
            should_move = magnitude > 0.01
        else:
            if self._head_engaged:
                self._head_engaged = magnitude > self.head_release_threshold
            else:
                ready = stable_for >= self.stability_delay_s
                interval_ok = now - self._last_move_at >= self.minimum_move_interval_s
                self._head_engaged = ready and interval_ok and magnitude > self.head_threshold
            should_move = self._head_engaged

        if should_move:
            self._last_move_at = now
        state = "LOCKED" if stable_for >= self.stability_delay_s else "ACQUIRING"
        return AttentionDecision(observation, state, should_move, stable_for)
