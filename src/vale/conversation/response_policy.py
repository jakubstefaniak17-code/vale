from __future__ import annotations

from dataclasses import replace

from vale.conversation.models import (
    CognitiveResponse,
    GazeIntent,
    MemoryProposal,
    MemorySource,
    MemoryType,
    ResponseType,
    SemanticReaction,
)
from vale.memory.models import ObjectLastSeen
from vale.scene.context import ConversationContextPacket


class CognitiveResponsePolicy:
    """Fail-closed validation and grounding against the authoritative world packet."""

    def validate(
        self,
        response: CognitiveResponse,
        packet: ConversationContextPacket,
        user_text: str,
        last_seen: ObjectLastSeen | None = None,
        privacy_memory_allowed: bool = True,
    ) -> CognitiveResponse:
        valid_ids = {item.object_id for item in packet.visible_objects}
        if packet.attention_target_id:
            valid_ids.add(packet.attention_target_id)
        gaze_target = response.gaze_target_id
        gaze_intent = response.gaze_intent
        if gaze_target is not None and gaze_target not in valid_ids:
            gaze_target = None
            gaze_intent = GazeIntent.USER_FACE if packet.person_present else GazeIntent.NEUTRAL
        object_gazes = {
            GazeIntent.OBJECT,
            GazeIntent.POINTED_OBJECT,
            GazeIntent.HELD_OBJECT,
            GazeIntent.GLANCE_OBJECT,
        }
        if gaze_intent in object_gazes and gaze_target is None:
            gaze_intent = GazeIntent.USER_FACE if packet.person_present else GazeIntent.NEUTRAL
        if gaze_intent not in object_gazes:
            gaze_target = None
        speech = response.speech_text.strip()[:600]
        response_type = response.response_type
        if response_type is ResponseType.SILENCE:
            speech = ""
        elif not speech:
            return CognitiveResponse.safe_error("Nie udało mi się przygotować pewnej odpowiedzi.")
        proposals: tuple[MemoryProposal, ...] = ()
        if privacy_memory_allowed and not packet.privacy_active:
            proposals = tuple(
                MemoryProposal(
                    item.content[:500],
                    MemoryType.UNCONFIRMED,
                    MemorySource.LLM_INFERENCE,
                    max(0.0, min(1.0, item.confidence)),
                    tuple(entity for entity in item.related_entity_ids if entity in valid_ids),
                    item.sensitivity,
                    "session",
                )
                for item in response.memory_proposals
                if item.content.strip()
            )
        grounded = replace(
            response,
            speech_text=speech,
            response_type=response_type,
            reaction_strength=max(0.0, min(1.0, response.reaction_strength)),
            gaze_intent=gaze_intent,
            gaze_target_id=gaze_target,
            memory_proposals=proposals,
            confidence=max(0.0, min(1.0, response.confidence)),
        )
        return self._ground_scene_answer(grounded, packet, user_text, last_seen)

    @staticmethod
    def _ground_scene_answer(
        response: CognitiveResponse,
        packet: ConversationContextPacket,
        user_text: str,
        last_seen: ObjectLastSeen | None,
    ) -> CognitiveResponse:
        question = user_text.casefold()
        objects = {item.object_id: item for item in packet.visible_objects}
        held_ids = [
            item.split(":", 1)[1]
            for item in packet.active_interactions
            if item.startswith("HOLDING:") and ":" in item
        ]
        if held_ids and any(phrase in question for phrase in ("co trzymam", "co teraz robi")):
            held = objects.get(held_ids[0])
            if held is not None:
                posture = "Siedzisz przy biurku i " if packet.person_posture == "SITTING" else ""
                return replace(
                    response,
                    speech_text=f"{posture}trzymasz {held.label}.",
                    semantic_reaction=SemanticReaction.ACKNOWLEDGE,
                    gaze_intent=GazeIntent.HELD_OBJECT,
                    gaze_target_id=held.object_id,
                    confidence=max(response.confidence, held.confidence),
                )
        if "gdzie" in question and last_seen is not None:
            visible = next(
                (item for item in packet.visible_objects if item.object_id == last_seen.object_id),
                None,
            )
            if visible is None:
                return replace(
                    response,
                    speech_text=(
                        f"Teraz go nie widzę. Ostatnio widziałem {last_seen.label} "
                        f"{last_seen.location_pl}."
                    ),
                    semantic_reaction=SemanticReaction.UNCERTAIN,
                    gaze_intent=GazeIntent.USER_FACE,
                    gaze_target_id=None,
                    confidence=min(response.confidence, last_seen.confidence),
                )
        scene_question = any(
            phrase in question
            for phrase in (
                "widz",
                "trzym",
                "robię",
                "robie",
                "wskaza",
                "przede mną",
                "przede mna",
                "gdzie jest",
                "co się zmieniło",
                "co sie zmienilo",
            )
        )
        if scene_question and packet.uncertainty == "high" and response.confidence > 0.65:
            return replace(
                response,
                speech_text=(
                    response.speech_text
                    if "nie jestem pew" in response.speech_text.casefold()
                    else f"Nie jestem pewien, ale {response.speech_text[:1].casefold()}"
                    f"{response.speech_text[1:]}"
                ),
                semantic_reaction=SemanticReaction.UNCERTAIN,
                confidence=0.65,
            )
        return response
