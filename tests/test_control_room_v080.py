from __future__ import annotations

import http.client
import json
import threading
import time
from pathlib import Path
from typing import cast

from vale.behavior.presence import PresenceEngine
from vale.control_room.events import EventBus
from vale.control_room.models import (
    BodyPose,
    Observation,
    RuntimeSnapshot,
    SocialIntent,
)
from vale.control_room.runtime import ControlRoomRuntime
from vale.control_room.server import ControlRoomServer
from vale.conversation.cloud_llm import OpenAICompatibleLanguageModelProvider
from vale.conversation.models import ConversationSnapshot, ConversationState
from vale.memory.presence_store import PresenceMemoryStore, PresenceMemoryType
from vale.personality.presence import CORE_VALUES, PresenceProfile


def test_runtime_snapshot_is_fully_serializable() -> None:
    encoded = json.dumps(RuntimeSnapshot().to_dict())
    assert '"version": "0.9.1"' in encoded
    assert '"intent": "OBSERVE"' in encoded
    assert '"ui_renders_per_second": 0.0' in encoded


def test_presence_engine_selects_listen_answer_and_no_response() -> None:
    engine = PresenceEngine()
    person = Observation(
        timestamp=1.0,
        source="test",
        person_present=True,
        confidence=0.9,
        center=(0.0, 0.0),
        looking_toward_vale=True,
        track_id="person-1",
    )
    _, _, listening, _, trace = engine.evaluate(
        person, ConversationSnapshot(state=ConversationState.LISTENING)
    )
    assert listening.intent is SocialIntent.LISTEN
    assert trace.steps[-1].code == "behavior_plan"

    _, _, speaking, _, _ = engine.evaluate(
        person, ConversationSnapshot(state=ConversationState.SPEAKING)
    )
    assert speaking.intent is SocialIntent.ANSWER

    _, _, silent, _, trace = engine.evaluate(
        person,
        ConversationSnapshot(),
        forced_event="NO_ACTIVITY",
    )
    assert silent.intent is SocialIntent.NO_RESPONSE
    assert any(step.code == "response_candidate_rejected" for step in trace.steps)


def test_character_profile_changes_runtime_regulators_and_preserves_values() -> None:
    engine = PresenceEngine()
    engine.set_profile(engine.profile.with_updates({"humor": 0.12, "curiosity": 0.44}))
    assert engine.profile.humor == 0.12
    assert engine.internal.curiosity == 0.44
    assert "no_manipulation" in CORE_VALUES
    assert "respect_privacy" in CORE_VALUES


def test_profile_round_trip(tmp_path: Path) -> None:
    target = tmp_path / "presence.yaml"
    profile = PresenceProfile(humor=0.31, initiative=0.22)
    profile.save(target)
    assert PresenceProfile.load(target) == profile


def test_presence_memory_save_and_retrieve(tmp_path: Path) -> None:
    store = PresenceMemoryStore(tmp_path / "memory.sqlite")
    try:
        record = store.save(
            PresenceMemoryType.PREFERENCE_HISTORY,
            "Użytkownik preferuje krótkie odpowiedzi",
            importance=0.8,
            confidence=0.95,
            evidence="explicit-user-statement:turn-4",
        )
        found = store.retrieve("krótkie odpowiedzi")
        assert found[0].memory_id == record.memory_id
        assert found[0].privacy_level == "normal"
    finally:
        store.close()


def test_self_history_requires_real_evidence(tmp_path: Path) -> None:
    store = PresenceMemoryStore(tmp_path / "memory.sqlite")
    try:
        try:
            store.save(
                PresenceMemoryType.SELF_HISTORY,
                "VALE wykonał zdarzenie",
                evidence="",
            )
        except ValueError as exc:
            assert "evidence" in str(exc)
        else:
            raise AssertionError("SELF_HISTORY accepted fabricated evidence")
    finally:
        store.close()


def test_cloud_provider_is_optional_and_reports_degraded_without_key() -> None:
    provider = OpenAICompatibleLanguageModelProvider("", "gpt-test")
    assert provider.health().ready is False
    assert "missing" in provider.health().detail


def test_event_bus_is_bounded_and_delivers_latest_event() -> None:
    bus = EventBus()
    subscription = bus.subscribe(capacity=2)
    try:
        bus.publish("one", {"n": 1})
        bus.publish("two", {"n": 2})
        bus.publish("three", {"n": 3})
        events = [subscription.channel.get_nowait(), subscription.channel.get_nowait()]
        assert [event.type for event in events] == ["two", "three"]
    finally:
        subscription.close()


class _FakeRuntime:
    def __init__(self) -> None:
        self.events = EventBus()
        self.submitted = ""

    def snapshot(self) -> RuntimeSnapshot:
        return RuntimeSnapshot()

    def profile(self) -> PresenceProfile:
        return PresenceProfile()

    def submit_text(self, text: str) -> bool:
        self.submitted = text
        return bool(text)

    def camera_jpeg(self) -> bytes | None:
        return b"jpeg"


def test_control_room_http_and_event_stream() -> None:
    runtime = _FakeRuntime()
    server = ControlRoomServer(("127.0.0.1", 0), cast(ControlRoomRuntime, runtime))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    try:
        connection = http.client.HTTPConnection(host, port, timeout=2)
        connection.request("GET", "/api/state")
        response = connection.getresponse()
        assert response.status == 200
        assert json.loads(response.read())["version"] == "0.9.1"

        connection.request(
            "POST",
            "/api/chat",
            json.dumps({"text": "Cześć"}),
            {"Content-Type": "application/json"},
        )
        response = connection.getresponse()
        assert response.status == 202
        response.read()
        assert runtime.submitted == "Cześć"

        stream = http.client.HTTPConnection(host, port, timeout=2)
        stream.request("GET", "/api/events")
        response = stream.getresponse()
        assert response.status == 200
        assert response.getheader("Content-Type", "").startswith("text/event-stream")
        stream.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_scenario_observation_uses_normal_presence_engine() -> None:
    current = Observation()
    simulated = ControlRoomRuntime._scenario_observation("USER_ENTERS_ROOM", current)
    engine = PresenceEngine()
    _, _, plan, _, _ = engine.evaluate(simulated, ConversationSnapshot())
    assert simulated.source == "scenario"
    assert plan.intent is SocialIntent.ATTEND_USER


def test_control_room_2_scenarios_drive_visible_robot_poses() -> None:
    engine = PresenceEngine()
    observation = Observation(person_present=True, confidence=0.9, center=(0.0, 0.0))

    _, _, aside, embodiment, _ = engine.evaluate(
        observation, ConversationSnapshot(), forced_event="USER_LOOKS_AWAY"
    )
    assert aside.intent is SocialIntent.LOOK_ASIDE
    assert embodiment.body_pose is BodyPose.LOOK_ASIDE

    _, _, curious, embodiment, _ = engine.evaluate(
        observation, ConversationSnapshot(), forced_event="LOUD_SOUND"
    )
    assert curious.intent is SocialIntent.ASK
    assert embodiment.body_pose is BodyPose.CURIOUS


def test_idle_behavior_is_rare_and_returns_a_visible_posture() -> None:
    engine = PresenceEngine()
    engine._absence_since = time.monotonic() - 25.0
    _, _, plan, embodiment, trace = engine.evaluate(Observation(), ConversationSnapshot())
    assert plan.intent is SocialIntent.LOOK_ASIDE
    assert embodiment.body_pose is BodyPose.LOOK_ASIDE
    assert any(step.code == "idle_posture_shift" for step in trace.steps)


def test_control_room_2_static_shell_contains_product_modes() -> None:
    static = Path(__file__).parents[1] / "src" / "vale" / "control_room" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    javascript = (static / "app.js").read_text(encoding="utf-8")

    assert "VALE STAGE" in html
    assert "CHARACTER LAB" in html
    assert "simulationOverlay" in html
    assert "new DigitalTwin" in javascript
    assert "CanvasTexture" in (static / "digital-twin.js").read_text(encoding="utf-8")
    assert "requestAnimationFrame(animate)" in javascript
    assert "/api/client-metrics" in javascript
