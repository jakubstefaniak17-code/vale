from __future__ import annotations

from vale.perception.attention import HumanAttentionSelector
from vale.perception.models import HumanAttentionTarget, HumanObservation, HumanState
from vale.understanding.models import BehaviorIntent


class BehaviorAttentionAdapter:
    """Maps a non-verbal intent onto the existing safe gaze selector."""

    def __init__(self, selector: HumanAttentionSelector | None = None) -> None:
        self.selector = selector or HumanAttentionSelector()

    def select(
        self,
        observation: HumanObservation | None,
        fast_state: HumanState,
        intent: BehaviorIntent,
        now: float,
    ) -> HumanAttentionTarget | None:
        target = self.selector.select(observation, fast_state, now)
        if intent is BehaviorIntent.IGNORE and observation is not None:
            neutral_state = HumanState(
                activity=fast_state.activity,
                confidence=fast_state.confidence,
                motion_salience=fast_state.motion_salience,
            )
            return self.selector.select(observation, neutral_state, now)
        return target

    def clear(self) -> None:
        self.selector.clear()
