from __future__ import annotations

import ast
import sqlite3
import time
from pathlib import Path
from threading import Event
from typing import Any

import numpy as np
import pytest

from tests.test_tracker import motion_config
from vale.audio.models import AudioChunk, AudioProviderMetrics, Transcript
from vale.audio.providers import TextOnlySpeechSynthesisProvider
from vale.audio.vad import EnergyVoiceActivityDetector
from vale.conversation.context import ContextAssembler
from vale.conversation.memory_policy import MemoryPolicy
from vale.conversation.models import (
    CognitiveResponse,
    ConversationState,
    GazeIntent,
    LanguageModelMetrics,
    MemoryProposal,
    MemorySource,
    MemoryType,
    ProviderHealth,
    ResponseType,
    SemanticReaction,
)
from vale.conversation.nonverbal import HeadGestureIntent, NonverbalBehaviorPlanner
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.conversation.providers import ScriptedLanguageModelProvider
from vale.conversation.response_policy import CognitiveResponsePolicy
from vale.conversation.runtime import ConversationRuntime
from vale.conversation.turn_taking import TurnTakingController
from vale.face.arbitration import FaceIntentArbiter
from vale.face.models import FaceIntent, FacePriority
from vale.memory.store import ConversationMemoryStore
from vale.motion.gestures import HeadGestureController, gesture_spec
from vale.motion.models import HeadPose
from vale.motion.planner import MotionPlanner
from vale.scene.context import ContextObject, ConversationContextPacket
from vale.scene.memory import SceneMemoryStore
from vale.scene.models import RelativeDepth
from vale.scene.scheduler import GPUResourceArbiter, TaskKind


class _BlockingProvider:
    def __init__(self) -> None:
        self.started = Event()
        self.cancelled = Event()

    def load(self) -> ProviderHealth:
        return self.health()

    def generate(self, system_prompt: str, user_prompt: str, on_token: Any = None) -> str:
        del system_prompt, user_prompt, on_token
        raise NotImplementedError

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: Any = None,
    ) -> dict[str, Any]:
        del system_prompt, user_prompt, schema, on_token
        self.started.set()
        self.cancelled.wait(2.0)
        raise RuntimeError("cancelled")

    def cancel(self) -> None:
        self.cancelled.set()

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(True, "blocking-test")

    def metrics(self) -> LanguageModelMetrics:
        return LanguageModelMetrics(model="blocking-test", device="test")


class _BargeInProvider(_BlockingProvider):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: Any = None,
    ) -> dict[str, Any]:
        del system_prompt, user_prompt, schema, on_token
        self.calls += 1
        if self.calls == 1:
            self.started.set()
            self.cancelled.wait(2.0)
            raise RuntimeError("cancelled first turn")
        return _response(speech_text="Rozumiem.")


class _MockSTT:
    def load(self) -> ProviderHealth:
        return self.health()

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> Transcript:
        assert samples.size > 0 and sample_rate == 16000
        return Transcript("Co trzymam?", "pl", 0.99, 12.0)

    def cancel(self) -> None:
        return None

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(True, "mock-stt")

    def metrics(self) -> AudioProviderMetrics:
        return AudioProviderMetrics(latency_ms=12.0)


class _MockTTS:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def load(self) -> ProviderHealth:
        return self.health()

    def speak(self, text: str) -> AudioProviderMetrics:
        self.spoken.append(text)
        return AudioProviderMetrics(latency_ms=18.0)

    def cancel(self) -> None:
        return None

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(True, "mock-tts")

    def metrics(self) -> AudioProviderMetrics:
        return AudioProviderMetrics(latency_ms=18.0 if self.spoken else 0.0)


class _MockMicrophone:
    def __init__(self) -> None:
        self.callback: Any = None
        self.active = False

    def start(self, callback: Any) -> ProviderHealth:
        self.callback = callback
        self.active = True
        return self.health()

    def emit(self, samples: np.ndarray, timestamp: float) -> None:
        assert self.callback is not None
        self.callback(AudioChunk(samples, 16000, timestamp))

    def stop(self) -> None:
        self.active = False

    def clear(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(self.active, "mock-microphone")


class _CaptureAwareTTS(_MockTTS):
    def __init__(self) -> None:
        super().__init__()
        self.runtime: ConversationRuntime | None = None
        self.capture_states: list[bool] = []

    def speak(self, text: str) -> AudioProviderMetrics:
        assert self.runtime is not None
        self.capture_states.append(self.runtime._capture_enabled)
        return super().speak(text)


def _response(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "speech_text": "Widzę kubek.",
        "response_type": "SHORT",
        "semantic_reaction": "ACKNOWLEDGE",
        "reaction_strength": 0.4,
        "gaze_intent": "USER_FACE",
        "gaze_target_id": None,
        "memory_proposals": [],
        "confidence": 0.8,
    }
    value.update(overrides)
    return value


def _packet(**overrides: object) -> ConversationContextPacket:
    value: dict[str, object] = {
        "timestamp": 10.0,
        "person_present": True,
        "visible_objects": (
            ContextObject("cup-1", "kubek", None, RelativeDepth.NEAR, "desk", 0.91),
        ),
        "active_interactions": (),
        "recent_changes": (),
        "attention_target_id": "cup-1",
        "privacy_active": False,
        "person_posture": "SITTING",
        "confidence": 0.91,
        "uncertainty": "low",
    }
    value.update(overrides)
    return ConversationContextPacket(**value)  # type: ignore[arg-type]


def test_cognitive_response_schema_is_closed_and_complete() -> None:
    schema = CognitiveResponse.json_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert schema["properties"]["reaction_strength"]["maximum"] == 1


def test_cognitive_response_rejects_unknown_enum() -> None:
    with pytest.raises(ValueError):
        CognitiveResponse.from_mapping(_response(semantic_reaction="DANCE"))


def test_response_policy_clamps_values_and_rejects_unknown_target() -> None:
    raw = CognitiveResponse.from_mapping(
        _response(
            reaction_strength=4.0,
            confidence=-2.0,
            gaze_intent="OBJECT",
            gaze_target_id="invented-object",
        )
    )
    result = CognitiveResponsePolicy().validate(raw, _packet(), "Co widzisz?")
    assert result.reaction_strength == 1.0
    assert result.confidence == 0.0
    assert result.gaze_target_id is None
    assert result.gaze_intent is GazeIntent.USER_FACE


def test_scene_grounding_overrides_hallucinated_held_object_answer() -> None:
    raw = CognitiveResponse.from_mapping(_response(speech_text="Trzymasz telefon."))
    result = CognitiveResponsePolicy().validate(
        raw,
        _packet(active_interactions=("HOLDING:cup-1",)),
        "Co trzymam?",
    )
    assert result.speech_text == "Siedzisz przy biurku i trzymasz kubek."
    assert result.gaze_target_id == "cup-1"
    assert result.confidence >= 0.91


def test_high_scene_uncertainty_is_reflected_in_answer() -> None:
    raw = CognitiveResponse.from_mapping(_response(confidence=0.99))
    result = CognitiveResponsePolicy().validate(
        raw, _packet(confidence=0.2, uncertainty="high"), "Co widzisz?"
    )
    assert result.confidence == 0.65
    assert result.semantic_reaction is SemanticReaction.UNCERTAIN
    assert "nie jestem pewien" in result.speech_text.casefold()


def test_camera_uncertainty_does_not_pollute_general_conversation() -> None:
    raw = CognitiveResponse.from_mapping(_response(speech_text="Potrafię rozmawiać po polsku."))
    result = CognitiveResponsePolicy().validate(
        raw,
        _packet(confidence=0.2, uncertainty="high"),
        "Co potrafisz?",
    )
    assert result.speech_text == "Potrafię rozmawiać po polsku."
    assert result.semantic_reaction is SemanticReaction.ACKNOWLEDGE


def test_context_marks_seen_memory_inference_and_unknown_separately(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "context.sqlite3")
    memory = store.remember(
        "Użytkownik lubi herbatę",
        MemoryType.USER,
        MemorySource.USER_EXPLICIT,
        1.0,
        True,
    )
    context = ContextAssembler().assemble(_packet(), "Co wiesz?", memories=(memory,))
    assert "visible_objects=cup-1=kubek" in context.user_prompt
    assert "USER_EXPLICIT; confirmed=True" in context.user_prompt
    assert "uncertainty=low" in context.user_prompt
    assert "never" not in context.user_prompt.casefold()
    store.close()


def test_explicit_memory_command_persists_and_can_be_deleted(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "memory.sqlite3")
    policy = MemoryPolicy(store)
    result = policy.handle_command("Zapamiętaj, że lubię zieloną herbatę")
    assert result.written == 1
    assert store.search("zielona herbata")[0].confirmed
    deleted = policy.handle_command("Zapomnij zieloną herbatę")
    assert deleted.deleted == 1
    assert not store.search("zielona herbata")
    store.close()


def test_llm_memory_proposal_is_unconfirmed_and_session_retained(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "memory.sqlite3")
    policy = MemoryPolicy(store)
    proposal = MemoryProposal(
        "Użytkownik może lubić jazz",
        MemoryType.USER,
        MemorySource.LLM_INFERENCE,
        0.7,
    )
    assert policy.accept_proposals((proposal,)) == 1
    assert not store.list_confirmed()
    found = store.search("jazz", include_unconfirmed=True)
    assert found[0].memory_type is MemoryType.UNCONFIRMED
    assert found[0].retention == "session"
    store.close()


def test_session_only_command_blocks_persistent_writes(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "memory.sqlite3")
    policy = MemoryPolicy(store)
    assert policy.handle_command("Nie zapisuj tej rozmowy").handled
    result = policy.handle_command("Zapamiętaj, że mam psa")
    assert result.written == 0
    assert policy.mode == "SESSION ONLY"
    assert not store.list_confirmed()
    store.close()


def test_orchestrator_privacy_does_not_call_model_or_store_dialogue(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "private.sqlite3")
    provider = ScriptedLanguageModelProvider(_response(speech_text="Nie powinno powstać"))
    orchestrator = ConversationOrchestrator(provider, store)
    response = orchestrator.process("Co widzisz?", _packet(privacy_active=True))
    assert response.gaze_intent is GazeIntent.NEUTRAL
    assert "prywatność" in response.speech_text.casefold()
    assert not orchestrator.dialogue
    count = store._connection.execute("SELECT COUNT(*) FROM conversation_turns").fetchone()[0]
    assert count == 0
    store.close()


def test_regular_dialogue_stays_in_ram_not_sqlite(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "dialogue.sqlite3")
    orchestrator = ConversationOrchestrator(ScriptedLanguageModelProvider(_response()), store)
    orchestrator.process("Co widzisz?", _packet())
    assert len(orchestrator.dialogue) == 2
    with sqlite3.connect(store.path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM conversation_turns").fetchone()[0] == 0
    store.close()


def test_last_seen_object_answer_is_explicitly_historical(tmp_path: Path) -> None:
    path = tmp_path / "scene.sqlite3"
    scene_store = SceneMemoryStore(path)
    scene_store._connection.execute(
        "INSERT INTO scene_objects VALUES (?, ?, ?, ?, ?)",
        ("phone-9", "telefon", 10.0, 20.0, "MOVABLE"),
    )
    scene_store._connection.execute(
        "INSERT INTO scene_observations(timestamp, object_id, confidence, x, y, width, "
        "height, relative_depth, provider) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (20.0, "phone-9", 0.88, 0.8, 0.6, 0.1, 0.2, "MID", "test"),
    )
    scene_store._connection.commit()
    scene_store.close()
    store = ConversationMemoryStore(path)
    orchestrator = ConversationOrchestrator(ScriptedLanguageModelProvider(_response()), store)
    response = orchestrator.process(
        "Gdzie jest telefon?",
        _packet(visible_objects=(), attention_target_id=None),
    )
    assert "teraz go nie widzę" in response.speech_text.casefold()
    assert "ostatnio widziałem telefon" in response.speech_text.casefold()
    assert "prawej stronie" in response.speech_text.casefold()
    assert response.confidence <= 0.88
    store.close()


def test_turn_taking_rejects_illegal_transition() -> None:
    turns = TurnTakingController()
    with pytest.raises(ValueError):
        turns.transition(ConversationState.SPEAKING, 1.0, "illegal")
    turns.transition(ConversationState.THINKING, 2.0, "text input")
    turns.transition(ConversationState.SPEAKING, 3.0, "answer")
    assert turns.state is ConversationState.SPEAKING


def test_privacy_transition_is_immediate_and_reversible() -> None:
    turns = TurnTakingController()
    turns.privacy(True, 1.0)
    assert turns.state is ConversationState.PRIVACY
    turns.privacy(False, 2.0)
    assert turns.state is ConversationState.IDLE


def test_nonverbal_planner_has_cooldown_and_natural_no_reaction() -> None:
    planner = NonverbalBehaviorPlanner(cooldown_seconds=1.0)
    first = planner.plan(SemanticReaction.AGREE, 0.7, GazeIntent.USER_FACE, 1.0)
    repeated = planner.plan(SemanticReaction.AGREE, 0.7, GazeIntent.USER_FACE, 1.2)
    assert first.head_gesture is HeadGestureIntent.NOD_SMALL
    assert repeated.semantic_intent is SemanticReaction.NO_REACTION
    for index, reaction in enumerate(
        (
            SemanticReaction.CURIOUS,
            SemanticReaction.THINK,
            SemanticReaction.AMUSED,
        ),
        start=1,
    ):
        planner.plan(reaction, 0.2, GazeIntent.USER_FACE, 3.0 + index)
    fifth = planner.plan(SemanticReaction.SURPRISED, 0.2, GazeIntent.USER_FACE, 8.0)
    assert fifth.reason == "natural variation"


def test_skeptical_expression_uses_asymmetric_brows_and_squint() -> None:
    plan = NonverbalBehaviorPlanner().plan(
        SemanticReaction.SKEPTICAL, 0.8, GazeIntent.USER_FACE, 1.0
    )
    assert plan.face_intent.left_brow != plan.face_intent.right_brow
    assert plan.face_intent.eye_squint > 0.0
    assert "brow_asymmetry" in plan.selected_behavior


def test_face_arbiter_prioritizes_privacy_over_reaction() -> None:
    arbiter = FaceIntentArbiter()
    arbiter.submit(
        FaceIntent(strength=1.0, priority=FacePriority.NONVERBAL_REACTION, expires_at=10.0)
    )
    arbiter.submit(FaceIntent.privacy())
    assert arbiter.current(2.0).priority is FacePriority.PRIVACY


def test_head_gesture_returns_pose_only_and_stops_on_estop() -> None:
    controller = HeadGestureController()
    assert controller.start(HeadGestureIntent.NOD_SMALL, HeadPose(90.0, 90.0), 1.0)
    assert isinstance(controller.pose(1.05), HeadPose)
    assert controller.pose(1.1, estop=True) is None
    assert not controller.active


@pytest.mark.parametrize(
    "intent",
    (HeadGestureIntent.NOD_SMALL, HeadGestureIntent.SHAKE_SMALL),
)
def test_conversation_gesture_is_routed_through_motion_planner(
    intent: HeadGestureIntent,
) -> None:
    controller = HeadGestureController()
    planner = MotionPlanner(motion_config())
    base = planner.actual_pose
    assert controller.start(intent, base, 1.0)
    desired = controller.pose(1.05)
    assert desired is not None
    state = planner.update(desired, 0.05)
    assert state.desired_pose == desired
    assert abs(state.velocity.pan_deg_s) <= planner.config.maximum_speed_deg_per_second
    assert abs(state.velocity.tilt_deg_s) <= planner.config.maximum_speed_deg_per_second


def test_think_gesture_is_interrupted_by_pointing_attention() -> None:
    controller = HeadGestureController()
    assert controller.start(HeadGestureIntent.THINK_UP, HeadPose(90.0, 90.0), 1.0)
    assert controller.pose(1.05) is not None
    assert controller.pose(1.1, attention_interrupt=True) is None
    assert not controller.active


def test_gesture_library_exposes_bounded_safety_metadata() -> None:
    for intent in HeadGestureIntent:
        spec = gesture_spec(intent)
        assert 0.0 <= spec.maximum_amplitude_deg <= 3.2
        assert spec.maximum_frequency_hz <= 1.0
        assert spec.interruptible
        assert spec.minimum_reaction_strength >= 0.0


def test_motion_disabled_suppresses_head_but_keeps_face_reaction() -> None:
    plan = NonverbalBehaviorPlanner().plan(
        SemanticReaction.AGREE,
        0.8,
        GazeIntent.USER_FACE,
        1.0,
        motion_enabled=False,
    )
    assert plan.head_gesture is HeadGestureIntent.NONE
    assert plan.face_intent.left_brow > 0.0


def test_conversation_modules_never_import_motion_command() -> None:
    root = Path(__file__).parents[1] / "src" / "vale"
    paths = list((root / "conversation").glob("*.py")) + [root / "motion" / "gestures.py"]
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert all(alias.name != "MotionCommand" for alias in node.names), path


def test_vad_uses_start_and_end_hysteresis() -> None:
    vad = EnergyVoiceActivityDetector(threshold_rms=0.1, start_blocks=2, end_blocks=2)
    loud = AudioChunk(np.ones(160, dtype=np.float32) * 0.2, 16000, 1.0)
    quiet = AudioChunk(np.zeros(160, dtype=np.float32), 16000, 2.0)
    assert not vad.process(loud).speech_started
    assert vad.process(loud).speech_started
    assert not vad.process(quiet).speech_ended
    assert vad.process(quiet).speech_ended


def test_adaptive_vad_keeps_a_quiet_phrase_open_during_short_pause() -> None:
    vad = EnergyVoiceActivityDetector(threshold_rms=0.01, start_blocks=2, end_blocks=4)
    speech = AudioChunk(np.ones(160, dtype=np.float32) * 0.04, 16000, 1.0)
    quiet = AudioChunk(np.zeros(160, dtype=np.float32), 16000, 2.0)
    vad.process(speech)
    assert vad.process(speech).speech_started
    for _ in range(3):
        assert not vad.process(quiet).speech_ended
    assert vad.process(speech).active
    for _ in range(3):
        assert not vad.process(quiet).speech_ended
    assert vad.process(quiet).speech_ended


def test_fast_text_mode_streams_plain_answer_without_structured_overhead(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "fast.sqlite3")
    provider = ScriptedLanguageModelProvider(
        _response(speech_text="<think>ukryte</think> Jasne, rozumiem cię.")
    )
    orchestrator = ConversationOrchestrator(provider, store, fast_text_mode=True)
    streamed: list[str] = []
    response = orchestrator.process("Rozumiesz mnie?", _packet(), streamed.append)
    assert response.speech_text == "Jasne, rozumiem cię."
    assert response.response_type is ResponseType.ANSWER
    assert orchestrator.last_context is not None
    assert "Zwróć wyłącznie obiekt JSON" not in orchestrator.last_context.system_prompt
    assert streamed
    store.close()


def test_gpu_arbiter_reserves_conversation_priority() -> None:
    arbiter = GPUResourceArbiter(6140)
    arbiter.set_conversation_priority(True, 3000)
    denied = arbiter.decide(TaskKind.VISION_VLM, 500, 0)
    assert not denied.allowed
    assert arbiter.recommended_depth_hz(3.0) == 0.5
    arbiter.set_conversation_priority(False)
    assert arbiter.decide(TaskKind.VISION_VLM, 500, 0).allowed


def test_runtime_processes_text_and_releases_gpu_priority(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "runtime.sqlite3")
    orchestrator = ConversationOrchestrator(ScriptedLanguageModelProvider(_response()), store)
    arbiter = GPUResourceArbiter(6140)
    runtime = ConversationRuntime(
        orchestrator,
        NonverbalBehaviorPlanner(),
        TextOnlySpeechSynthesisProvider(),
        gpu_arbiter=arbiter,
    )
    runtime.update_world(_packet(user_engaged=True, motion_state="ENABLED"))
    runtime.start()
    assert runtime.submit_text("Co widzisz?")
    deadline = time.monotonic() + 2.0
    while runtime.snapshot().response is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert runtime.snapshot().response is not None
    assert runtime.snapshot().state is ConversationState.IDLE
    assert not arbiter.conversation_active
    assert runtime.consume_head_gesture() is HeadGestureIntent.NONE
    time.sleep(0.3)
    assert runtime.consume_head_gesture() is HeadGestureIntent.NOD_MICRO
    runtime.set_privacy(True)
    assert runtime.snapshot().state is ConversationState.PRIVACY
    assert runtime.turns.state is ConversationState.PRIVACY
    assert not runtime.submit_text("ukryte")
    runtime.close()


def test_mock_audio_flows_from_utterance_through_stt_to_tts(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "audio.sqlite3")
    tts = _MockTTS()
    runtime = ConversationRuntime(
        ConversationOrchestrator(ScriptedLanguageModelProvider(_response()), store),
        NonverbalBehaviorPlanner(),
        tts,
        stt=_MockSTT(),
    )
    runtime.update_world(_packet(user_engaged=True, motion_state="ENABLED"))
    runtime.start()
    assert runtime.submit_audio(np.ones(1600, dtype=np.float32) * 0.1)
    deadline = time.monotonic() + 2.0
    while not tts.spoken and time.monotonic() < deadline:
        time.sleep(0.01)
    assert tts.spoken == ["Widzę kubek."]
    assert runtime.snapshot().user_text == "Co trzymam?"
    assert runtime.snapshot().stt_latency_ms == 12.0
    assert runtime.snapshot().tts_latency_ms == 18.0
    runtime.close()


def test_microphone_is_suppressed_during_tts_and_resumes_after_turn(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "no-echo.sqlite3")
    microphone = _MockMicrophone()
    tts = _CaptureAwareTTS()
    runtime = ConversationRuntime(
        ConversationOrchestrator(ScriptedLanguageModelProvider(_response()), store),
        NonverbalBehaviorPlanner(),
        tts,
        stt=_MockSTT(),
        microphone=microphone,
        vad=EnergyVoiceActivityDetector(0.05, start_blocks=1, end_blocks=1),
        minimum_utterance_seconds=0.01,
    )
    tts.runtime = runtime
    runtime.update_world(_packet(user_engaged=True, motion_state="ENABLED"))
    runtime.start()
    assert runtime.start_listening().ready
    microphone.emit(np.ones(800, dtype=np.float32) * 0.2, 1.0)
    microphone.emit(np.zeros(800, dtype=np.float32), 1.05)
    deadline = time.monotonic() + 2.0
    while not tts.spoken and time.monotonic() < deadline:
        time.sleep(0.01)
    assert tts.capture_states == [False]
    deadline = time.monotonic() + 2.0
    while not runtime._capture_enabled and time.monotonic() < deadline:
        time.sleep(0.01)
    assert runtime._capture_enabled
    runtime.close()


def test_privacy_during_generation_cannot_publish_late_response(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "cancel.sqlite3")
    provider = _BlockingProvider()
    runtime = ConversationRuntime(
        ConversationOrchestrator(provider, store),
        NonverbalBehaviorPlanner(),
        TextOnlySpeechSynthesisProvider(),
    )
    runtime.update_world(_packet())
    runtime.start()
    assert runtime.submit_text("Powolne pytanie")
    assert provider.started.wait(1.0)
    runtime.set_privacy(True)
    deadline = time.monotonic() + 1.0
    while runtime.snapshot().state is not ConversationState.PRIVACY and time.monotonic() < deadline:
        time.sleep(0.01)
    assert runtime.snapshot().state is ConversationState.PRIVACY
    assert runtime.snapshot().response is None
    runtime.close()


def test_stop_during_generation_keeps_interrupted_state(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "stop.sqlite3")
    provider = _BlockingProvider()
    runtime = ConversationRuntime(
        ConversationOrchestrator(provider, store),
        NonverbalBehaviorPlanner(),
        TextOnlySpeechSynthesisProvider(),
    )
    runtime.update_world(_packet())
    runtime.start()
    assert runtime.submit_text("Powolne pytanie")
    assert provider.started.wait(1.0)
    runtime.stop_speaking()
    time.sleep(0.05)
    assert runtime.snapshot().state is ConversationState.INTERRUPTED
    assert runtime.snapshot().response is None
    runtime.close()


def test_barge_in_cannot_publish_fallback_from_cancelled_turn(tmp_path: Path) -> None:
    store = ConversationMemoryStore(tmp_path / "barge-in.sqlite3")
    provider = _BargeInProvider()
    runtime = ConversationRuntime(
        ConversationOrchestrator(provider, store),
        NonverbalBehaviorPlanner(),
        TextOnlySpeechSynthesisProvider(),
    )
    runtime.update_world(_packet())
    runtime.start()
    assert runtime.submit_text("Pierwsza długa odpowiedź")
    assert provider.started.wait(1.0)
    assert runtime.submit_text("Przerwij i odpowiedz krótko")
    deadline = time.monotonic() + 2.0
    while (
        runtime.snapshot().response is None
        or runtime.snapshot().response.speech_text != "Rozumiem."
    ) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert runtime.snapshot().response is not None
    assert runtime.snapshot().response.speech_text == "Rozumiem."
    assert "Model rozmowy" not in runtime.snapshot().response.speech_text
    runtime.close()
