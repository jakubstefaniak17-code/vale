from __future__ import annotations

import re
from dataclasses import dataclass

from vale.conversation.models import MemoryProposal, MemorySource, MemoryType
from vale.memory.store import ConversationMemoryStore


@dataclass(frozen=True, slots=True)
class MemoryCommandResult:
    handled: bool
    response_text: str = ""
    written: int = 0
    deleted: int = 0


class MemoryPolicy:
    """The only boundary allowed to persist LLM or user memory proposals."""

    def __init__(self, store: ConversationMemoryStore, enabled: bool = True) -> None:
        self.store = store
        self.enabled = enabled
        self.session_only = False
        self.block_current_turn = False

    @property
    def mode(self) -> str:
        return "OFF" if not self.enabled else "SESSION ONLY" if self.session_only else "ON"

    def begin_turn(self) -> None:
        self.block_current_turn = False

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def handle_command(self, text: str, previous_user_text: str = "") -> MemoryCommandResult:
        normalized = " ".join(text.casefold().strip().split())
        if normalized in {"nie zapisuj tej rozmowy", "nie zapisuj rozmowy"}:
            self.session_only = True
            return MemoryCommandResult(True, "Dobrze. Ta rozmowa pozostanie tylko w pamięci sesji.")
        if normalized.startswith("nie zapisuj tego"):
            self.block_current_turn = True
            return MemoryCommandResult(True, "Dobrze. Tego nie zapiszę.")
        if normalized in {"włącz pamięć", "wlacz pamiec"}:
            self.enabled = True
            self.session_only = False
            return MemoryCommandResult(True, "Pamięć trwała jest włączona.")
        if normalized in {"wyłącz pamięć", "wylacz pamiec"}:
            self.enabled = False
            return MemoryCommandResult(True, "Pamięć trwała jest wyłączona.")
        if normalized in {"co o mnie pamiętasz?", "co o mnie pamiętasz", "co pamietasz o mnie?"}:
            items = self.store.list_confirmed(8) if self.enabled else ()
            if not items:
                return MemoryCommandResult(True, "Nie mam zapisanych trwałych informacji o tobie.")
            summary = "; ".join(item.content for item in items)
            return MemoryCommandResult(True, f"Pamiętam: {summary}")
        if normalized in {"co pamiętasz z dzisiaj?", "co pamiętasz z dzisiaj"}:
            items = self.store.list_confirmed(20) if self.enabled else ()
            return MemoryCommandResult(
                True,
                "Z dzisiaj pamiętam: " + "; ".join(item.content for item in items)
                if items
                else "Nie mam zapisanych wspomnień z dzisiaj.",
            )
        if normalized in {"zapomnij wszystko z dzisiaj", "usuń wszystko z dzisiaj"}:
            count = self.store.forget_today() if self.enabled else 0
            return MemoryCommandResult(
                True, f"Usunąłem {count} wspomnień z dzisiaj.", deleted=count
            )
        remember = re.match(
            r"^(?:zapamiętaj|zapamietaj)(?:,?\s+że|,?\s+ze)?\s+(.+)$", text.strip(), re.I
        )
        if remember:
            content = remember.group(1).strip()
            if content.casefold() == "to" and previous_user_text:
                content = previous_user_text
            if not self.enabled or self.session_only or self.block_current_turn:
                return MemoryCommandResult(True, "Zapamiętam to tylko do końca tej sesji.")
            self.store.remember(
                content,
                MemoryType.USER,
                MemorySource.USER_EXPLICIT,
                1.0,
                True,
            )
            return MemoryCommandResult(True, "Zapamiętałem.", written=1)
        forget = re.match(r"^(?:zapomnij|usuń(?: to)? wspomnienie)\s*(.*)$", text.strip(), re.I)
        if forget:
            query = forget.group(1).strip() or previous_user_text
            count = self.store.delete_matching(query) if self.enabled and query else 0
            return MemoryCommandResult(
                True, f"Usunąłem {count} pasujących wspomnień.", deleted=count
            )
        return MemoryCommandResult(False)

    def accept_proposals(self, proposals: tuple[MemoryProposal, ...]) -> int:
        if not self.enabled or self.session_only or self.block_current_turn:
            return 0
        written = 0
        for proposal in proposals:
            if not proposal.content.strip():
                continue
            if proposal.source in {
                MemorySource.USER_EXPLICIT,
                MemorySource.USER_CONFIRMED_INFERENCE,
            }:
                self.store.apply_proposal(proposal, confirmed=True)
                written += 1
            elif proposal.source in {MemorySource.SCENE_OBSERVATION, MemorySource.SYSTEM_EVENT}:
                if proposal.confidence >= 0.8:
                    self.store.apply_proposal(proposal, confirmed=True)
                    written += 1
            elif proposal.source is MemorySource.LLM_INFERENCE:
                unconfirmed = MemoryProposal(
                    proposal.content,
                    MemoryType.UNCONFIRMED,
                    proposal.source,
                    proposal.confidence,
                    proposal.related_entity_ids,
                    proposal.sensitivity,
                    "session",
                )
                self.store.apply_proposal(unconfirmed, confirmed=False)
                written += 1
        return written
