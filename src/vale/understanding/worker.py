from __future__ import annotations

from collections import deque
from dataclasses import replace
from threading import Condition, Lock, Thread
from time import monotonic, perf_counter

import numpy as np

from vale.perception.models import ActivityState, GestureType, HumanObservation, HumanState
from vale.understanding.action_provider import ActionRecognitionProvider
from vale.understanding.action_recognizer import TemporalActionRecognizer
from vale.understanding.behavior import BehaviorEngine
from vale.understanding.episodes import EpisodeBuilder
from vale.understanding.fusion import SemanticFusion
from vale.understanding.models import (
    ActionType,
    BehaviorIntent,
    Evidence,
    EvidenceSource,
    HumanUnderstandingState,
    KnowledgeLevel,
    Locomotion,
    Posture,
    Presence,
    SemanticEventType,
    UnderstandingMetrics,
    UnderstandingSnapshot,
)
from vale.understanding.novelty import NoveltyScorer
from vale.understanding.routines import RoutineMiner
from vale.understanding.salience import SocialSalienceScorer
from vale.understanding.semantic_events import SemanticEventEngine
from vale.understanding.semantic_vision import SemanticVisionWorker
from vale.understanding.world_model import HumanWorldModel


class UnderstandingPipeline:
    """Event-driven cognitive pipeline with no actuator dependency."""

    def __init__(
        self,
        action_provider: ActionRecognitionProvider,
        semantic_worker: SemanticVisionWorker,
        routine_miner: RoutineMiner | None = None,
        action_window_seconds: float = 3.0,
    ) -> None:
        self.recognizer = TemporalActionRecognizer(action_provider, action_window_seconds)
        self.semantic_worker = semantic_worker
        self.events = SemanticEventEngine()
        self.episodes = EpisodeBuilder()
        self.world = HumanWorldModel()
        self.novelty = NoveltyScorer()
        self.salience = SocialSalienceScorer()
        self.behavior = BehaviorEngine()
        self.fusion = SemanticFusion()
        self.routines = routine_miner or RoutineMiner()
        self._processed_closed_ids: deque[str] = deque(maxlen=64)
        self._event_times: deque[float] = deque(maxlen=128)
        self._updates = 0
        self._unknown = 0
        self._last_snapshot = UnderstandingSnapshot()

    def update(
        self,
        observation: HumanObservation | None,
        fast_state: HumanState,
        now: float,
        emergency: bool = False,
    ) -> UnderstandingSnapshot:
        started = perf_counter()
        action = self.recognizer.update(observation, fast_state, now)
        events = self.events.update(observation, fast_state, action, now)
        self._event_times.extend(event.timestamp for event in events)
        episode = self.episodes.update(events, now)
        for closed in self.episodes.closed:
            if closed.episode_id not in self._processed_closed_ids:
                self.routines.observe(closed)
                self._processed_closed_ids.append(closed.episode_id)
        novelty = self.novelty.score(action.type, fast_state.motion_salience, events, now)
        social = self.salience.score(action.type, events)
        triggers = {
            SemanticEventType.POSSIBLE_DRINKING,
            SemanticEventType.POSSIBLE_EATING,
            SemanticEventType.POSSIBLE_PHONE_USE,
            SemanticEventType.UNKNOWN_MEANINGFUL_ACTION,
            SemanticEventType.USER_REACHED,
        }
        meaningful = next(
            (event.type.value for event in reversed(events) if event.type in triggers), None
        )
        if meaningful is not None or novelty >= 0.8:
            self.semantic_worker.trigger(meaningful or "HIGH_NOVELTY", now)
        semantic = self.fusion.fuse(action, self.semantic_worker.result())
        observed = self._observed_facts(observation, fast_state)
        posture, locomotion = self._state_categories(fast_state)
        preliminary = HumanUnderstandingState(
            "" if observation is None else observation.person_id,
            now,
            Presence.ABSENT if observation is None else Presence.PRESENT,
            0.0 if observation is None else observation.confidence,
            0.0 if observation is None else observation.confidence,
            posture,
            locomotion,
            action,
            action_confidence=action.confidence,
            left_hand_state=self._hand_state(fast_state.gesture, True),
            right_hand_state=self._hand_state(fast_state.gesture, False),
            body_motion_level=fast_state.motion_salience,
            motion_salience=fast_state.motion_salience,
            attention_target_candidate=self._attention_candidate(action.type),
            novelty=novelty,
            social_salience=social,
            semantic=semantic,
            current_episode_id="" if episode is None else episode.episode_id,
            routine_candidate=self.routines.patterns[-1].pattern_id
            if self.routines.patterns
            else "",
            last_significant_event=events[-1].type if events else None,
            observed_facts=observed,
            inferred_context=() if semantic.action == "UNKNOWN" else (semantic,),
        )
        decision = self.behavior.decide(preliminary, events, now, emergency)
        state = replace(preliminary, behavior_intent=decision.intent)
        try:
            self.world.update(state, events, episode)
        except Exception:
            state = replace(state, behavior_intent=BehaviorIntent.IGNORE)
        self._updates += 1
        if action.type is ActionType.UNKNOWN:
            self._unknown += 1
        self._prune_event_times(now)
        metrics = UnderstandingMetrics(
            self.recognizer.last_latency_ms,
            self.semantic_worker.last_latency_ms,
            (perf_counter() - started) * 1000.0,
            self._event_rate(now),
            unknown_ratio=self._unknown / self._updates,
            behavior_reaction_rate=sum(
                item.intent is not BehaviorIntent.IGNORE for _, item in self.behavior.history
            )
            / max(1, len(self.behavior.history)),
            reaction_suppression_rate=self.behavior.suppressed_decisions
            / max(1, self.behavior.total_decisions),
            routine_candidates=len(self.routines.patterns),
        )
        self._last_snapshot = UnderstandingSnapshot(
            now,
            state,
            events,
            episode,
            self.routines.patterns,
            metrics,
            self.recognizer.provider.available,
            self.recognizer.provider.name,
            self.recognizer.last_error,
        )
        return self._last_snapshot

    def clear(self) -> None:
        self.recognizer.clear()
        self.events.clear()
        self.episodes.clear()
        self.world.clear()
        self.novelty.clear()
        self.behavior.clear()
        self.semantic_worker.clear()
        self._processed_closed_ids.clear()
        self._event_times.clear()
        self._updates = 0
        self._unknown = 0
        self._last_snapshot = UnderstandingSnapshot()

    def close(self) -> None:
        self.clear()
        self.recognizer.close()
        self.semantic_worker.close()

    @staticmethod
    def _observed_facts(
        observation: HumanObservation | None, state: HumanState
    ) -> tuple[Evidence, ...]:
        if observation is None:
            return (Evidence("person not currently visible", EvidenceSource.GEOMETRY, 1.0),)
        return (
            Evidence(
                f"posture geometry: {state.activity.value}",
                EvidenceSource.GEOMETRY,
                state.confidence,
            ),
            Evidence(
                f"motion salience: {state.motion_salience:.2f}",
                EvidenceSource.GEOMETRY,
                max(0.5, state.confidence),
                KnowledgeLevel.OBSERVATION,
            ),
        )

    @staticmethod
    def _state_categories(state: HumanState) -> tuple[Posture, Locomotion]:
        posture = {
            ActivityState.SITTING: Posture.SITTING,
            ActivityState.STANDING: Posture.STANDING,
            ActivityState.CROUCHING: Posture.CROUCHING,
            ActivityState.LEANING: Posture.LEANING,
        }.get(state.activity, Posture.UNKNOWN)
        locomotion = {
            ActivityState.STATIONARY: Locomotion.STATIONARY,
            ActivityState.WALKING: Locomotion.WALKING,
            ActivityState.APPROACHING: Locomotion.APPROACHING,
            ActivityState.MOVING_AWAY: Locomotion.MOVING_AWAY,
        }.get(state.activity, Locomotion.UNKNOWN)
        return posture, locomotion

    @staticmethod
    def _hand_state(gesture: GestureType, left: bool) -> str:
        value = gesture.value
        if "BOTH" in value or (("LEFT" in value) if left else ("RIGHT" in value)):
            return value
        return "NEUTRAL"

    @staticmethod
    def _attention_candidate(action: ActionType) -> str:
        if action in {
            ActionType.WAVING,
            ActionType.POINTING,
            ActionType.REACHING,
            ActionType.HAND_TO_FACE,
            ActionType.HAND_TO_MOUTH,
        }:
            return "HAND"
        return "FACE"

    def _prune_event_times(self, now: float) -> None:
        while self._event_times and self._event_times[0] < now - 10.0:
            self._event_times.popleft()

    def _event_rate(self, now: float) -> float:
        self._prune_event_times(now)
        return len(self._event_times) / 10.0


class HumanUnderstandingWorker:
    """Latest-state worker; stale updates are replaced instead of queued."""

    def __init__(self, pipeline: UnderstandingPipeline, inference_hz: float = 10.0) -> None:
        self.pipeline = pipeline
        self.interval = 1.0 / max(1.0, inference_hz)
        self._condition = Condition()
        self._lock = Lock()
        self._pending: tuple[HumanObservation | None, HumanState, float, bool] | None = None
        self._snapshot = UnderstandingSnapshot()
        self._enabled = True
        self._running = False
        self._thread: Thread | None = None
        self._dropped = 0

    def start(self) -> None:
        self.pipeline.semantic_worker.start()
        if self._running:
            return
        self._running = True
        self._thread = Thread(target=self._run, name="vale-human-understanding", daemon=True)
        self._thread.start()

    def submit(
        self,
        observation: HumanObservation | None,
        state: HumanState,
        timestamp: float,
        emergency: bool = False,
        frame: np.ndarray | None = None,
    ) -> None:
        if not self._enabled:
            return
        if frame is not None:
            self.pipeline.semantic_worker.add_frame(frame)
        with self._condition:
            if self._pending is not None:
                self._dropped += 1
            self._pending = (observation, state, timestamp, emergency)
            self._condition.notify()

    def snapshot(self) -> UnderstandingSnapshot:
        with self._lock:
            return replace(
                self._snapshot,
                metrics=replace(self._snapshot.metrics, dropped_updates=self._dropped),
            )

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.pipeline.semantic_worker.set_enabled(
            enabled and self.pipeline.semantic_worker.provider.available
        )
        if not enabled:
            with self._condition:
                self._pending = None
            self.pipeline.clear()
            with self._lock:
                self._snapshot = UnderstandingSnapshot()

    def close(self) -> None:
        self._running = False
        with self._condition:
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.pipeline.close()

    def _run(self) -> None:
        last_run = float("-inf")
        while self._running:
            with self._condition:
                if self._pending is None and self._running:
                    self._condition.wait(timeout=0.25)
                pending, self._pending = self._pending, None
            if pending is None or not self._enabled:
                continue
            delay = self.interval - (monotonic() - last_run)
            if delay > 0:
                with self._condition:
                    self._condition.wait(timeout=delay)
            observation, state, timestamp, emergency = pending
            try:
                snapshot = self.pipeline.update(observation, state, timestamp, emergency)
            except Exception as exc:
                snapshot = UnderstandingSnapshot(
                    timestamp=timestamp,
                    error=f"{type(exc).__name__}: {exc}",
                    provider_available=False,
                )
            with self._lock:
                self._snapshot = snapshot
            last_run = monotonic()
