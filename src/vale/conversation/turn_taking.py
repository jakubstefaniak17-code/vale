from __future__ import annotations

from dataclasses import dataclass

from vale.conversation.models import ConversationState

_ALLOWED: dict[ConversationState, frozenset[ConversationState]] = {
    ConversationState.IDLE: frozenset(
        {ConversationState.LISTENING, ConversationState.THINKING, ConversationState.PRIVACY}
    ),
    ConversationState.LISTENING: frozenset(
        {ConversationState.TRANSCRIBING, ConversationState.IDLE, ConversationState.PRIVACY}
    ),
    ConversationState.TRANSCRIBING: frozenset(
        {ConversationState.THINKING, ConversationState.ERROR, ConversationState.PRIVACY}
    ),
    ConversationState.THINKING: frozenset(
        {
            ConversationState.SPEAKING,
            ConversationState.LISTENING,
            ConversationState.INTERRUPTED,
            ConversationState.ERROR,
            ConversationState.PRIVACY,
        }
    ),
    ConversationState.SPEAKING: frozenset(
        {
            ConversationState.LISTENING,
            ConversationState.IDLE,
            ConversationState.INTERRUPTED,
            ConversationState.ERROR,
            ConversationState.PRIVACY,
        }
    ),
    ConversationState.INTERRUPTED: frozenset(
        {ConversationState.LISTENING, ConversationState.IDLE, ConversationState.PRIVACY}
    ),
    ConversationState.PRIVACY: frozenset({ConversationState.IDLE}),
    ConversationState.ERROR: frozenset(
        {ConversationState.IDLE, ConversationState.LISTENING, ConversationState.PRIVACY}
    ),
}


@dataclass(frozen=True, slots=True)
class TurnTransition:
    previous: ConversationState
    current: ConversationState
    timestamp: float
    reason: str


class TurnTakingController:
    def __init__(self) -> None:
        self.state = ConversationState.IDLE
        self.last_transition = TurnTransition(
            ConversationState.IDLE, ConversationState.IDLE, 0.0, "initial"
        )

    def transition(
        self,
        target: ConversationState,
        timestamp: float,
        reason: str,
        force: bool = False,
    ) -> TurnTransition:
        if target is self.state:
            return self.last_transition
        if not force and target not in _ALLOWED[self.state]:
            raise ValueError(f"invalid conversation transition: {self.state} -> {target}")
        previous = self.state
        self.state = target
        self.last_transition = TurnTransition(previous, target, timestamp, reason)
        return self.last_transition

    def privacy(self, active: bool, timestamp: float) -> TurnTransition:
        return self.transition(
            ConversationState.PRIVACY if active else ConversationState.IDLE,
            timestamp,
            "privacy on" if active else "privacy off",
            force=True,
        )

    def interrupt(self, timestamp: float) -> TurnTransition:
        return self.transition(
            ConversationState.INTERRUPTED,
            timestamp,
            "user stop/barge-in",
            force=True,
        )
