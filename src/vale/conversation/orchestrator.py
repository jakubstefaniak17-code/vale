from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import replace

from vale.conversation.context import AssembledContext, ContextAssembler
from vale.conversation.memory_policy import MemoryPolicy
from vale.conversation.models import (
    CognitiveResponse,
    DialogueTurn,
    GazeIntent,
    ResponseType,
    SemanticReaction,
)
from vale.conversation.providers import LanguageModelProvider, TokenCallback
from vale.conversation.response_policy import CognitiveResponsePolicy
from vale.memory.models import ObjectLastSeen
from vale.memory.store import ConversationMemoryStore
from vale.scene.context import ConversationContextPacket


class ConversationOrchestrator:
    """Coordinates one grounded turn; it owns no camera, actuator or MotionCommand."""

    def __init__(
        self,
        provider: LanguageModelProvider,
        memory_store: ConversationMemoryStore,
        memory_policy: MemoryPolicy | None = None,
        context_assembler: ContextAssembler | None = None,
        response_policy: CognitiveResponsePolicy | None = None,
        maximum_turns: int = 12,
        fast_text_mode: bool = False,
    ) -> None:
        self.provider = provider
        self.memory_store = memory_store
        self.memory_policy = memory_policy or MemoryPolicy(memory_store)
        self.context_assembler = context_assembler or ContextAssembler()
        self.response_policy = response_policy or CognitiveResponsePolicy()
        self.dialogue: deque[DialogueTurn] = deque(maxlen=maximum_turns * 2)
        self.last_context: AssembledContext | None = None
        self.last_memory_retrieved_count = 0
        self.last_memory_written_count = 0
        self.fast_text_mode = fast_text_mode

    def process(
        self,
        user_text: str,
        packet: ConversationContextPacket,
        on_token: TokenCallback | None = None,
    ) -> CognitiveResponse:
        cleaned = user_text.strip()
        if not cleaned:
            return CognitiveResponse.safe_error("Wpisz pytanie, żebym mógł odpowiedzieć.")
        if packet.privacy_active:
            return CognitiveResponse(
                "Pełna prywatność jest włączona. Nie korzystam teraz z kamery ani pamięci.",
                ResponseType.ACKNOWLEDGE,
                SemanticReaction.ACKNOWLEDGE,
                0.2,
                GazeIntent.NEUTRAL,
                None,
                (),
                1.0,
            )
        previous_user = next(
            (turn.text for turn in reversed(self.dialogue) if turn.role == "user"), ""
        )
        self.memory_policy.begin_turn()
        self.last_memory_retrieved_count = 0
        self.last_memory_written_count = 0
        command = self.memory_policy.handle_command(cleaned, previous_user)
        timestamp = time.time()
        if command.handled:
            response = CognitiveResponse(
                command.response_text,
                ResponseType.ACKNOWLEDGE,
                SemanticReaction.ACKNOWLEDGE,
                0.35,
                GazeIntent.USER_FACE,
                None,
                (),
                1.0,
            )
            self._append_dialogue(cleaned, response.speech_text, timestamp)
            self.last_memory_written_count = command.written
            return response
        memories = (
            self.memory_store.search(cleaned, limit=5)
            if self.memory_policy.enabled and not self.memory_policy.session_only
            else ()
        )
        last_seen = self._last_seen_for_question(cleaned)
        self.last_memory_retrieved_count = len(memories) + int(last_seen is not None)
        assemble = (
            self.context_assembler.assemble_fast
            if self.fast_text_mode
            else self.context_assembler.assemble
        )
        context = assemble(packet, cleaned, tuple(self.dialogue), memories, last_seen)
        self.last_context = context
        try:
            if self.fast_text_mode:
                generated = self.provider.generate(
                    context.system_prompt,
                    context.user_prompt,
                    on_token,
                )
                speech = self._clean_plain_response(generated)
                if not speech:
                    raise ValueError("empty language model response")
                response = CognitiveResponse(
                    speech,
                    ResponseType.ANSWER,
                    SemanticReaction.NEUTRAL,
                    0.0,
                    GazeIntent.USER_FACE,
                    None,
                    (),
                    0.75,
                )
            else:
                raw = self.provider.generate_structured(
                    context.system_prompt,
                    context.user_prompt,
                    CognitiveResponse.json_schema(),
                )
                response = CognitiveResponse.from_mapping(raw)
            response = self.response_policy.validate(
                response,
                packet,
                cleaned,
                last_seen,
                privacy_memory_allowed=self.memory_policy.enabled,
            )
            self.last_memory_written_count = self.memory_policy.accept_proposals(
                response.memory_proposals
            )
        except Exception:
            response = CognitiveResponse.safe_error(
                "Model rozmowy nie jest teraz dostępny. Percepcja i sterowanie nadal działają."
            )
        self._append_dialogue(cleaned, response.speech_text, timestamp)
        return response

    @staticmethod
    def _clean_plain_response(text: str) -> str:
        cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
        cleaned = cleaned.replace("<|im_end|>", "").strip()
        cleaned = re.sub(r"^(VALE|Asystent)\s*:\s*", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip().strip('"')[:600]

    def cancel(self) -> None:
        self.provider.cancel()

    def clear_session(self) -> None:
        self.dialogue.clear()
        self.last_context = None
        self.last_memory_retrieved_count = 0
        self.last_memory_written_count = 0
        self.provider.cancel()

    def _append_dialogue(self, user_text: str, speech_text: str, timestamp: float) -> None:
        self.dialogue.append(DialogueTurn("user", user_text, timestamp))
        if speech_text:
            self.dialogue.append(DialogueTurn("assistant", speech_text, timestamp))

    def _last_seen_for_question(self, text: str) -> ObjectLastSeen | None:
        normalized = text.casefold()
        if "gdzie" not in normalized and "ostatnio widział" not in normalized:
            return None
        words = re.findall(r"[a-ząćęłńóśźż]+", normalized)
        stop = {"gdzie", "jest", "są", "sa", "był", "byla", "ostatnio", "widziałeś", "mój", "moja"}
        candidates = [word for word in words if word not in stop]
        for label in reversed(candidates):
            result = self.memory_store.last_seen_object(label.rstrip("aęyowi"))
            if result is not None:
                return result
        return None

    def force_uncertain(self, response: CognitiveResponse) -> CognitiveResponse:
        return replace(
            response,
            semantic_reaction=SemanticReaction.UNCERTAIN,
            confidence=min(response.confidence, 0.5),
        )
