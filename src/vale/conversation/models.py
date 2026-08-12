from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ConversationState(StrEnum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    TRANSCRIBING = "TRANSCRIBING"
    THINKING = "THINKING"
    SPEAKING = "SPEAKING"
    INTERRUPTED = "INTERRUPTED"
    PRIVACY = "PRIVACY"
    ERROR = "ERROR"


class ResponseType(StrEnum):
    ANSWER = "ANSWER"
    ACKNOWLEDGE = "ACKNOWLEDGE"
    QUESTION = "QUESTION"
    CORRECTION = "CORRECTION"
    UNCERTAIN = "UNCERTAIN"
    # Compatibility values accepted from 0.7 development builds and benchmark records.
    SPEECH = "SPEECH"
    SHORT = "SHORT"
    SILENCE = "SILENCE"
    ERROR = "ERROR"


class SemanticReaction(StrEnum):
    NEUTRAL = "NEUTRAL"
    NO_REACTION = "NO_REACTION"
    ACKNOWLEDGE = "ACKNOWLEDGE"
    AGREE = "AGREE"
    DISAGREE = "DISAGREE"
    THINK = "THINK"
    SKEPTICAL = "SKEPTICAL"
    CURIOUS = "CURIOUS"
    AMUSED = "AMUSED"
    SURPRISED = "SURPRISED"
    UNCERTAIN = "UNCERTAIN"
    LISTEN = "LISTEN"
    REFLECT = "REFLECT"
    REFOCUS = "REFOCUS"


class GazeIntent(StrEnum):
    KEEP_CURRENT = "KEEP_CURRENT"
    USER_FACE = "USER_FACE"
    POINTED_OBJECT = "POINTED_OBJECT"
    HELD_OBJECT = "HELD_OBJECT"
    GLANCE_OBJECT = "GLANCE_OBJECT"
    LOOK_AWAY = "LOOK_AWAY"
    # Internal directional intents retained for the behavior planner.
    OBJECT = "OBJECT"
    LOOK_UP = "LOOK_UP"
    LOOK_DOWN = "LOOK_DOWN"
    LOOK_LEFT = "LOOK_LEFT"
    LOOK_RIGHT = "LOOK_RIGHT"
    NEUTRAL = "NEUTRAL"


class MemoryType(StrEnum):
    WORKING = "WORKING"
    EPISODIC = "EPISODIC"
    USER = "USER"
    OBJECT = "OBJECT"
    UNCONFIRMED = "UNCONFIRMED"


class MemorySource(StrEnum):
    USER_EXPLICIT = "USER_EXPLICIT"
    SCENE_OBSERVATION = "SCENE_OBSERVATION"
    SYSTEM_EVENT = "SYSTEM_EVENT"
    LLM_INFERENCE = "LLM_INFERENCE"
    USER_CONFIRMED_INFERENCE = "USER_CONFIRMED_INFERENCE"


@dataclass(frozen=True, slots=True)
class MemoryProposal:
    content: str
    memory_type: MemoryType = MemoryType.UNCONFIRMED
    source: MemorySource = MemorySource.LLM_INFERENCE
    confidence: float = 0.5
    related_entity_ids: tuple[str, ...] = ()
    sensitivity: str = "normal"
    retention: str = "session"

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> MemoryProposal:
        related = value.get("related_entity_ids", ())
        if not isinstance(related, (list, tuple)):
            related = ()
        return cls(
            content=str(value.get("content", "")).strip(),
            memory_type=MemoryType(str(value.get("memory_type", "UNCONFIRMED"))),
            source=MemorySource(str(value.get("source", "LLM_INFERENCE"))),
            confidence=float(value.get("confidence", 0.5)),
            related_entity_ids=tuple(str(item) for item in related),
            sensitivity=str(value.get("sensitivity", "normal")),
            retention=str(value.get("retention", "session")),
        )


@dataclass(frozen=True, slots=True)
class CognitiveResponse:
    speech_text: str
    response_type: ResponseType
    semantic_reaction: SemanticReaction
    reaction_strength: float
    gaze_intent: GazeIntent
    gaze_target_id: str | None
    memory_proposals: tuple[MemoryProposal, ...]
    confidence: float

    @classmethod
    def safe_error(
        cls, message: str = "Nie mogę teraz przygotować odpowiedzi."
    ) -> CognitiveResponse:
        return cls(
            message,
            ResponseType.ERROR,
            SemanticReaction.UNCERTAIN,
            0.2,
            GazeIntent.USER_FACE,
            None,
            (),
            0.0,
        )

    @classmethod
    def from_mapping(cls, value: dict[str, Any]) -> CognitiveResponse:
        proposals_raw = value.get("memory_proposals", ())
        proposals = (
            tuple(
                MemoryProposal.from_mapping(item)
                for item in proposals_raw
                if isinstance(item, dict)
            )
            if isinstance(proposals_raw, list)
            else ()
        )
        target = value.get("gaze_target_id")
        return cls(
            speech_text=str(value.get("speech_text", "")).strip(),
            response_type=ResponseType(str(value.get("response_type", "ERROR"))),
            semantic_reaction=SemanticReaction(str(value.get("semantic_reaction", "UNCERTAIN"))),
            reaction_strength=float(value.get("reaction_strength", 0.2)),
            gaze_intent=GazeIntent(str(value.get("gaze_intent", "USER_FACE"))),
            gaze_target_id=None if target in {None, "", "null"} else str(target),
            memory_proposals=proposals,
            confidence=float(value.get("confidence", 0.0)),
        )

    @staticmethod
    def json_schema() -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "speech_text": {"type": "string", "maxLength": 600},
                "response_type": {
                    "type": "string",
                    "enum": [
                        ResponseType.ANSWER.value,
                        ResponseType.ACKNOWLEDGE.value,
                        ResponseType.QUESTION.value,
                        ResponseType.CORRECTION.value,
                        ResponseType.UNCERTAIN.value,
                        ResponseType.SILENCE.value,
                    ],
                },
                "semantic_reaction": {
                    "type": "string",
                    "enum": [item.value for item in SemanticReaction],
                },
                "reaction_strength": {"type": "number", "minimum": 0, "maximum": 1},
                "gaze_intent": {
                    "type": "string",
                    "enum": [
                        GazeIntent.KEEP_CURRENT.value,
                        GazeIntent.USER_FACE.value,
                        GazeIntent.POINTED_OBJECT.value,
                        GazeIntent.HELD_OBJECT.value,
                        GazeIntent.GLANCE_OBJECT.value,
                        GazeIntent.LOOK_AWAY.value,
                    ],
                },
                "gaze_target_id": {"type": ["string", "null"]},
                "memory_proposals": {
                    "type": "array",
                    "maxItems": 3,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "content": {"type": "string", "maxLength": 500},
                            "memory_type": {
                                "type": "string",
                                "enum": [item.value for item in MemoryType],
                            },
                            "source": {
                                "type": "string",
                                "enum": [item.value for item in MemorySource],
                            },
                            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                            "related_entity_ids": {
                                "type": "array",
                                "items": {"type": "string"},
                                "maxItems": 5,
                            },
                            "sensitivity": {"type": "string"},
                            "retention": {"type": "string"},
                        },
                        "required": [
                            "content",
                            "memory_type",
                            "source",
                            "confidence",
                            "related_entity_ids",
                            "sensitivity",
                            "retention",
                        ],
                    },
                },
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
            "required": [
                "speech_text",
                "response_type",
                "semantic_reaction",
                "reaction_strength",
                "gaze_intent",
                "gaze_target_id",
                "memory_proposals",
                "confidence",
            ],
        }


@dataclass(frozen=True, slots=True)
class DialogueTurn:
    role: str
    text: str
    timestamp: float


@dataclass(frozen=True, slots=True)
class PersonaProfile:
    directness: float = 0.8
    humor: float = 0.35
    irony: float = 0.25
    warmth: float = 0.65
    curiosity: float = 0.7
    assertiveness: float = 0.55
    verbosity: float = 0.3
    social_energy: float = 0.5


@dataclass(frozen=True, slots=True)
class LanguageModelMetrics:
    model: str = "missing"
    device: str = "none"
    load_time_ms: float = 0.0
    prompt_tokens: int = 0
    generated_tokens: int = 0
    time_to_first_token_ms: float = 0.0
    total_latency_ms: float = 0.0
    tokens_per_second: float = 0.0
    ram_mb: int = 0
    vram_mb: int = 0
    unload_time_ms: float = 0.0
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ProviderHealth:
    ready: bool
    name: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class ConversationSnapshot:
    state: ConversationState = ConversationState.IDLE
    user_text: str = ""
    response: CognitiveResponse | None = None
    streaming_text: str = ""
    context_summary: str = ""
    model_health: ProviderHealth = field(
        default_factory=lambda: ProviderHealth(False, "missing", "not initialized")
    )
    llm_metrics: LanguageModelMetrics = field(default_factory=LanguageModelMetrics)
    stt_status: str = "MISSING"
    tts_status: str = "MISSING"
    microphone_active: bool = False
    memory_mode: str = "ON"
    stt_latency_ms: float = 0.0
    tts_latency_ms: float = 0.0
    memory_retrieved_count: int = 0
    memory_written_count: int = 0
    reaction_selected: str = "NO_REACTION"
    error: str | None = None
