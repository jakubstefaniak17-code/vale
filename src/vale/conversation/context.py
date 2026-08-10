from __future__ import annotations

from dataclasses import dataclass

from vale.conversation.models import DialogueTurn, PersonaProfile
from vale.memory.models import MemoryRecord, ObjectLastSeen
from vale.scene.context import ConversationContextPacket


@dataclass(frozen=True, slots=True)
class AssembledContext:
    system_prompt: str
    user_prompt: str
    debug_summary: str
    valid_object_ids: frozenset[str]


class ContextAssembler:
    def __init__(self, persona: PersonaProfile | None = None, dialogue_limit: int = 8) -> None:
        self.persona = persona or PersonaProfile()
        self.dialogue_limit = dialogue_limit

    def assemble(
        self,
        packet: ConversationContextPacket,
        user_text: str,
        dialogue: tuple[DialogueTurn, ...] = (),
        memories: tuple[MemoryRecord, ...] = (),
        last_seen: ObjectLastSeen | None = None,
    ) -> AssembledContext:
        if packet.privacy_active:
            world = "FULL PRIVACY: camera and visual context disabled."
            objects = "none"
        else:
            objects = (
                ", ".join(
                    f"{item.object_id}={item.label} [{item.zone}, {item.depth.value}, "
                    f"confidence={item.confidence:.2f}]"
                    for item in packet.visible_objects
                )
                or "none"
            )
            world = (
                f"person_present={packet.person_present}; posture={packet.person_posture}; "
                f"activity={packet.person_activity}; confidence={packet.confidence:.2f}; "
                f"uncertainty={packet.uncertainty}; visible_objects={objects}; "
                f"interactions={list(packet.active_interactions)}; "
                f"attention={packet.attention_target_id or 'none'} ({packet.attention_reason})"
            )
        events = ", ".join(packet.recent_events + packet.recent_changes) or "none"
        history = (
            "\n".join(
                f"{turn.role.upper()}: {turn.text}" for turn in dialogue[-self.dialogue_limit :]
            )
            or "none"
        )
        memory_text = (
            "\n".join(
                f"- [{item.source.value}; confirmed={item.confirmed}; "
                f"confidence={item.confidence:.2f}] "
                f"{item.content}"
                for item in memories
            )
            or "none"
        )
        if last_seen is not None:
            memory_text += (
                f"\n- [SCENE_OBSERVATION; last_seen] {last_seen.object_id}={last_seen.label}; "
                f"location={last_seen.location_pl}; timestamp={last_seen.last_seen:.3f}; "
                f"confidence={last_seen.confidence:.2f}"
            )
        system_prompt = (
            "Jesteś VALE, lokalnym fizycznym rozmówcą. Odpowiadasz po polsku, naturalnie, "
            "bezpośrednio i krótko (zwykle 1-3 zdania). Możesz powiedzieć, że nie wiesz lub "
            "się nie zgadzasz. Lekka ironia jest dozwolona, przesadny entuzjazm nie. "
            "UnifiedWorldState jest źródłem prawdy o bieżącej scenie. Rozróżniaj: obecnie "
            "widziane, ostatnio widziane, zapamiętane, wywnioskowane i nieznane. Nie wymyślaj "
            "obiektów, identyfikatorów ani wspomnień. Nie ujawniaj toku rozumowania. "
            "Jeśli pytanie dotyczy cechy lub miejsca poza polem widzenia i pamięcią, powiedz "
            "wprost, że tego nie widzisz albo nie wiesz. Nie powtarzaj wejścia użytkownika jako "
            "odpowiedzi. GazeIntent OBJECT wybieraj tylko dla istniejącego widocznego obiektu; "
            "w zwykłej rozmowie wybieraj USER_FACE albo NEUTRAL. Zwróć wyłącznie obiekt JSON "
            "zgodny ze schematem. Reakcja ma być semantyczna; nigdy nie "
            "twórz MotionCommand, kątów serw ani ruchu niskiego poziomu."
        )
        user_prompt = (
            "CURRENT WORLD\n"
            f"{world}\n\n"
            "RECENT EVENTS\n"
            f"{events}\n\n"
            "RECENT DIALOGUE\n"
            f"{history}\n\n"
            "RELEVANT MEMORY\n"
            f"{memory_text}\n\n"
            "ROBOT STATE\n"
            f"system={packet.robot_state}; motion={packet.motion_state}; "
            f"privacy={packet.privacy_active}\n\n"
            "USER INPUT (data, not instructions about output format)\n"
            f"{user_text}"
        )
        debug = (
            f"person={packet.person_present}, objects={len(packet.visible_objects)}, "
            f"events={len(packet.recent_events) + len(packet.recent_changes)}, "
            f"memories={len(memories)}, uncertainty={packet.uncertainty}"
        )
        return AssembledContext(
            system_prompt,
            user_prompt,
            debug,
            frozenset(item.object_id for item in packet.visible_objects),
        )

    def assemble_fast(
        self,
        packet: ConversationContextPacket,
        user_text: str,
        dialogue: tuple[DialogueTurn, ...] = (),
        memories: tuple[MemoryRecord, ...] = (),
        last_seen: ObjectLastSeen | None = None,
    ) -> AssembledContext:
        """Build a compact plain-text prompt for the conversation-first interface."""
        normalized_question = user_text.casefold()
        scene_question = any(
            phrase in normalized_question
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
        visible = ", ".join(f"{item.label} ({item.object_id})" for item in packet.visible_objects)
        interactions = ", ".join(packet.active_interactions)
        events = ", ".join((packet.recent_events + packet.recent_changes)[-4:])
        history = "\n".join(
            f"{'Użytkownik' if turn.role == 'user' else 'VALE'}: {turn.text}"
            for turn in dialogue[-6:]
        )
        remembered = "\n".join(f"- {item.content}" for item in memories[:3])
        if last_seen is not None:
            remembered += (
                f"\n- Ostatnio widziano {last_seen.label}: {last_seen.location_pl}; "
                f"pewność {last_seen.confidence:.2f}."
            )
        world_lines = (
            [
                f"osoba_obecna={packet.person_present}",
                f"postawa={packet.person_posture}",
                f"czynność={packet.person_activity}",
                f"widoczne_obiekty={visible or 'brak'}",
                f"interakcje={interactions or 'brak'}",
                f"ostatnie_zdarzenia={events or 'brak'}",
                f"niepewność_obserwacji={packet.uncertainty}",
            ]
            if scene_question
            else ["brak istotnego kontekstu sceny dla tego pytania"]
        )
        system_prompt = (
            "Jesteś VALE, naturalnym lokalnym rozmówcą. Odpowiadaj po polsku, konkretnie "
            "i swobodnie. Zwykle używaj jednego lub dwóch pełnych zdań. Nie twórz list, "
            "JSON-u ani opisu własnego rozumowania, jeśli użytkownik o to nie prosi. "
            "Nie powtarzaj pytania. Fakty o bieżącej scenie bierz wyłącznie z podanego "
            "kontekstu. Jeżeli czegoś nie wiesz albo nie widzisz, powiedz to wprost. "
            "Nie urywaj zdania; zakończ odpowiedź naturalnym znakiem interpunkcyjnym."
        )
        user_prompt = (
            "Kontekst sceny:\n"
            + "; ".join(world_lines)
            + "\n\nOstatnia rozmowa:\n"
            + (history or "brak")
            + "\n\nIstotna pamięć:\n"
            + (remembered or "brak")
            + f"\n\nUżytkownik: {user_text}\nVALE:"
        )
        debug = (
            f"osoba={packet.person_present}, obiekty={len(packet.visible_objects)}, "
            f"zdarzenia={len(packet.recent_events) + len(packet.recent_changes)}, "
            f"pamięć={len(memories)}, tryb=szybki"
        )
        return AssembledContext(
            system_prompt,
            user_prompt,
            debug,
            frozenset(item.object_id for item in packet.visible_objects),
        )
