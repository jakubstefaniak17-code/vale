from __future__ import annotations

from tests.human_factory import human_observation
from vale.perception.models import HumanState
from vale.understanding.action_provider import TemporalRuleActionProvider
from vale.understanding.action_recognizer import TemporalActionRecognizer
from vale.understanding.episodes import EpisodeBuilder
from vale.understanding.models import (
    ActionType,
    Episode,
    EvidenceSource,
    RecognizedAction,
    SemanticEventType,
    SemanticHumanEvent,
)
from vale.understanding.routines import RoutineMiner, RoutineStore
from vale.understanding.semantic_events import SemanticEventEngine


def event(kind: SemanticEventType, timestamp: float = 0.0) -> SemanticHumanEvent:
    return SemanticHumanEvent(timestamp, "person-1", kind, 0.9, (), EvidenceSource.DERIVED)


def test_enter_leave_return_and_deduplication() -> None:
    engine = SemanticEventEngine(cooldown_seconds=1.0, lost_seconds=0.5)
    observation = human_observation(0.0)
    entered = engine.update(observation, HumanState(), RecognizedAction(), 0.0)
    assert [item.type for item in entered] == [SemanticEventType.PERSON_ENTERED]
    assert not engine.update(observation, HumanState(), RecognizedAction(), 0.1)
    left = engine.update(None, HumanState(), RecognizedAction(), 0.6)
    assert [item.type for item in left] == [SemanticEventType.PERSON_LEFT]
    returned = engine.update(human_observation(1.0), HumanState(), RecognizedAction(), 1.0)
    assert [item.type for item in returned] == [SemanticEventType.USER_RETURNED]


def test_wave_does_not_repeat_every_update() -> None:
    engine = SemanticEventEngine(cooldown_seconds=2.0)
    observation = human_observation(0.0)
    action = RecognizedAction(ActionType.WAVING, 0.9, 0.0)
    first = engine.update(observation, HumanState(), action, 0.0)
    second = engine.update(human_observation(0.1), HumanState(), action, 0.1)
    assert SemanticEventType.USER_WAVED in {item.type for item in first}
    assert SemanticEventType.USER_WAVED not in {item.type for item in second}


def test_action_provider_exception_falls_back_to_unknown() -> None:
    class BrokenProvider(TemporalRuleActionProvider):
        def recognize(self, features, fast_state):  # type: ignore[no-untyped-def]
            raise RuntimeError("broken")

    recognizer = TemporalActionRecognizer(BrokenProvider())
    recognizer.update(human_observation(0.0), HumanState(), 0.0)
    result = recognizer.update(human_observation(0.2), HumanState(), 0.2)
    assert result.type is ActionType.UNKNOWN
    assert recognizer.last_error is not None


def test_episode_start_update_close_and_association() -> None:
    builder = EpisodeBuilder(timeout_seconds=10.0)
    builder.update((event(SemanticEventType.PERSON_ENTERED),), 0.0)
    builder.update(
        (
            event(SemanticEventType.DESK_ACTIVITY, 1.0),
            event(SemanticEventType.USER_STOOD_UP, 2.0),
            event(SemanticEventType.USER_STARTED_WALKING, 3.0),
        ),
        3.0,
    )
    builder.update((event(SemanticEventType.PERSON_LEFT, 4.0),), 4.0)
    assert builder.current is None
    closed = builder.closed[-1]
    assert not closed.open and closed.ended_at == 4.0
    assert len(closed.events) == 5
    assert "interruption" in closed.summary


def test_episode_timeout() -> None:
    builder = EpisodeBuilder(timeout_seconds=5.0)
    builder.update((event(SemanticEventType.PERSON_ENTERED),), 0.0)
    builder.update((), 6.0)
    assert builder.current is None and len(builder.closed) == 1


def routine_episode(index: int, random: bool = False) -> Episode:
    kinds = (
        (SemanticEventType.PERSON_ENTERED, SemanticEventType.USER_WAVED)
        if random
        else (
            SemanticEventType.DESK_ACTIVITY,
            SemanticEventType.USER_STOOD_UP,
            SemanticEventType.PERSON_LEFT,
        )
    )
    events = tuple(event(kind, index * 10.0 + offset) for offset, kind in enumerate(kinds))
    return Episode(
        f"episode-{index}",
        "person-1",
        index * 10.0,
        index * 10.0 + 4.0,
        events,
        "TEST",
        "",
        0.9,
        open=False,
    )


def test_repeated_sequences_create_pattern_but_random_do_not() -> None:
    miner = RoutineMiner(minimum_occurrences=3)
    assert miner.observe(routine_episode(0)) is None
    assert miner.observe(routine_episode(1, random=True)) is None
    assert miner.observe(routine_episode(2)) is None
    pattern = miner.observe(routine_episode(3))
    assert pattern is not None and pattern.occurrences == 3
    assert len(miner.patterns) == 1


def test_routine_sqlite_round_trip_contains_metadata_only(tmp_path) -> None:  # type: ignore[no-untyped-def]
    store = RoutineStore(tmp_path / "routines.sqlite")
    miner = RoutineMiner(minimum_occurrences=2, store=store)
    miner.observe(routine_episode(0))
    pattern = miner.observe(routine_episode(1))
    assert pattern is not None
    loaded = store.load()
    assert loaded == (pattern,)
    assert "image" not in (tmp_path / "routines.sqlite").read_bytes().lower().decode(
        "latin1", errors="ignore"
    )
