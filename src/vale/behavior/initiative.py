from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class InitiativeKind(StrEnum):
    NONE = "NONE"
    NONVERBAL = "NONVERBAL"
    VERBAL = "VERBAL"


@dataclass(frozen=True, slots=True)
class InitiativeContext:
    now: float
    person_present: bool
    user_busy: bool = False
    conversation_active: bool = False
    privacy: bool = False
    quiet_mode: bool = False
    explicit_suppression: bool = False
    seconds_since_interaction: float = 0.0
    novelty: float = 0.0
    relevance: float = 0.0
    opportunity: float = 0.0
    relationship: float = 0.2


@dataclass(frozen=True, slots=True)
class InitiativeDecision:
    kind: InitiativeKind
    value: float
    interruption_cost: float
    reason: str
    prompt: str = ""

    @property
    def allowed(self) -> bool:
        return self.kind is not InitiativeKind.NONE


class InitiativeController:
    """A bounded value-vs-interruption gate; it never bypasses privacy or quiet."""

    def __init__(
        self,
        cooldown_seconds: float = 180.0,
        session_budget: int = 3,
        verbal_threshold: float = 0.30,
    ) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.session_budget = session_budget
        self.verbal_threshold = verbal_threshold
        self.last_initiative_at = float("-inf")
        self.used = 0

    def decide(self, context: InitiativeContext, *, commit: bool = False) -> InitiativeDecision:
        if context.privacy:
            return InitiativeDecision(InitiativeKind.NONE, 0.0, 1.0, "privacy gate")
        if context.quiet_mode or context.explicit_suppression:
            return InitiativeDecision(InitiativeKind.NONE, 0.0, 1.0, "quiet/suppression gate")
        if not context.person_present:
            return InitiativeDecision(InitiativeKind.NONE, 0.0, 0.8, "no person present")
        if self.used >= self.session_budget:
            return InitiativeDecision(InitiativeKind.NONE, 0.0, 0.9, "session budget exhausted")
        if context.now - self.last_initiative_at < self.cooldown_seconds:
            return InitiativeDecision(InitiativeKind.NONE, 0.0, 0.7, "cooldown active")
        value = (
            context.novelty * 0.34
            + context.relevance * 0.30
            + context.opportunity * 0.22
            + context.relationship * 0.14
        )
        interruption = (
            (0.65 if context.user_busy else 0.0)
            + (0.75 if context.conversation_active else 0.0)
            + (0.18 if context.seconds_since_interaction < 20.0 else 0.0)
        )
        margin = value - interruption
        if margin < 0.12:
            return InitiativeDecision(
                InitiativeKind.NONE, value, interruption, "cost exceeds value"
            )
        kind = (
            InitiativeKind.VERBAL if margin >= self.verbal_threshold else InitiativeKind.NONVERBAL
        )
        prompt = (
            "Zainicjuj jedną krótką, naturalną wypowiedź wynikającą z bieżącego kontekstu. "
            "Nie wymuszaj odpowiedzi i nie używaj asystenckich formułek."
            if kind is InitiativeKind.VERBAL
            else ""
        )
        if commit:
            self.last_initiative_at = context.now
            self.used += 1
        return InitiativeDecision(
            kind, value, interruption, "value exceeds interruption cost", prompt
        )
