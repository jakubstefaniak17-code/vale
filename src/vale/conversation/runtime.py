from __future__ import annotations

import re
import time
from collections import deque
from dataclasses import replace
from threading import Condition, Event, RLock, Thread

import numpy as np

from vale.audio.models import AudioChunk
from vale.audio.providers import (
    AudioInputProvider,
    SpeechSynthesisProvider,
    SpeechToTextProvider,
)
from vale.audio.vad import EnergyVoiceActivityDetector
from vale.conversation.models import (
    ConversationSnapshot,
    ConversationState,
    ProviderHealth,
)
from vale.conversation.nonverbal import (
    HeadGestureIntent,
    NonverbalBehaviorPlanner,
    NonverbalPlan,
)
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.conversation.turn_taking import TurnTakingController
from vale.face.models import FaceIntent, FacePriority
from vale.scene.context import ConversationContextPacket
from vale.scene.scheduler import GPUResourceArbiter


class ConversationRuntime:
    """Background text/audio conversation worker that never blocks camera/UI updates."""

    def __init__(
        self,
        orchestrator: ConversationOrchestrator,
        nonverbal: NonverbalBehaviorPlanner,
        tts: SpeechSynthesisProvider,
        stt: SpeechToTextProvider | None = None,
        microphone: AudioInputProvider | None = None,
        vad: EnergyVoiceActivityDetector | None = None,
        gpu_arbiter: GPUResourceArbiter | None = None,
        llm_reserve_mb: int = 3000,
        minimum_utterance_seconds: float = 0.35,
    ) -> None:
        self.orchestrator = orchestrator
        self.nonverbal = nonverbal
        self.tts = tts
        self.stt = stt
        self.microphone = microphone
        self.vad = vad or EnergyVoiceActivityDetector()
        self.gpu_arbiter = gpu_arbiter
        self.llm_reserve_mb = llm_reserve_mb
        self.minimum_utterance_seconds = minimum_utterance_seconds
        self.turns = TurnTakingController()
        self._condition = Condition()
        self._lock = RLock()
        self._pending_text: deque[str] = deque(maxlen=3)
        self._pending_audio: deque[np.ndarray] = deque(maxlen=1)
        self._audio_blocks: list[np.ndarray] = []
        self._pre_roll: deque[np.ndarray] = deque(maxlen=6)
        self._stop = False
        self._cancel_turn = Event()
        self._warmup = False
        self._audio_warm_thread: Thread | None = None
        self._privacy = False
        self._capture_enabled = False
        self._thread: Thread | None = None
        self._snapshot = ConversationSnapshot(
            model_health=orchestrator.provider.health(),
            memory_mode=orchestrator.memory_policy.mode,
        )
        self._packet = ConversationContextPacket(0.0, False, (), (), (), None, False)
        self._plan: NonverbalPlan | None = None
        self._pending_head_gesture = HeadGestureIntent.NONE
        self._pending_head_gesture_at = float("inf")
        self._turn_generation = 0

    def start(self, load_model: bool = False) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop = False
        self._warmup = load_model
        self._thread = Thread(target=self._work, name="vale-conversation", daemon=True)
        self._thread.start()
        if load_model:
            with self._condition:
                self._condition.notify()

    def update_world(self, packet: ConversationContextPacket) -> None:
        with self._lock:
            self._packet = packet

    def submit_text(self, text: str) -> bool:
        cleaned = text.strip()
        if not cleaned or self._privacy:
            return False
        if self.snapshot().state in {
            ConversationState.THINKING,
            ConversationState.TRANSCRIBING,
            ConversationState.SPEAKING,
        }:
            self.stop_speaking()
        self._cancel_turn.clear()
        with self._condition:
            self._pending_text.append(cleaned)
            self._condition.notify()
        return True

    def submit_audio(self, samples: np.ndarray) -> bool:
        if samples.size == 0 or self._privacy or self.stt is None:
            return False
        if self.snapshot().state in {
            ConversationState.THINKING,
            ConversationState.SPEAKING,
        }:
            self.stop_speaking()
        self._cancel_turn.clear()
        with self._condition:
            self._pending_audio.clear()
            self._pending_audio.append(np.asarray(samples, dtype=np.float32).copy())
            self._condition.notify()
        return True

    def start_listening(self) -> ProviderHealth:
        if self.microphone is None or self.stt is None:
            return ProviderHealth(False, "microphone", "audio bundle missing; text mode active")
        if self._privacy:
            return ProviderHealth(False, "microphone", "privacy active")
        if self.snapshot().state in {
            ConversationState.THINKING,
            ConversationState.TRANSCRIBING,
            ConversationState.SPEAKING,
        }:
            self.stop_speaking()
            self._cancel_turn.clear()
        health = self.microphone.start(self._on_audio)
        if health.ready:
            with self._lock:
                self._capture_enabled = True
                self._audio_blocks.clear()
                self._pre_roll.clear()
                self.vad.reset()
            self.turns.transition(
                ConversationState.LISTENING,
                time.monotonic(),
                "microphone active",
                force=True,
            )
            self._set_state(ConversationState.LISTENING)
        return health

    def stop_listening(self) -> None:
        with self._lock:
            self._capture_enabled = False
        if self.microphone is not None:
            self.microphone.stop()
        self.vad.reset()
        with self._lock:
            self._audio_blocks.clear()
            self._pre_roll.clear()
        if not self._privacy:
            self.turns.transition(
                ConversationState.IDLE, time.monotonic(), "listening stopped", True
            )
            self._set_state(ConversationState.IDLE)

    def stop_speaking(self) -> None:
        with self._lock:
            self._turn_generation += 1
        self._cancel_turn.set()
        self.tts.cancel()
        if self.stt is not None:
            self.stt.cancel()
        self.orchestrator.cancel()
        with self._condition:
            self._pending_text.clear()
            self._pending_audio.clear()
        self.turns.interrupt(time.monotonic())
        self._set_state(ConversationState.INTERRUPTED)

    def set_privacy(self, active: bool) -> None:
        self._privacy = active
        if active:
            self.stop_speaking()
            if self.microphone is not None:
                self.microphone.stop()
                self.microphone.clear()
            self.orchestrator.clear_session()
            with self._condition:
                self._pending_text.clear()
                self._pending_audio.clear()
                self._audio_blocks.clear()
                self._pre_roll.clear()
            self._plan = None
            self._pending_head_gesture = HeadGestureIntent.NONE
            self._pending_head_gesture_at = float("inf")
            self.turns.privacy(True, time.monotonic())
            self._set_state(ConversationState.PRIVACY)
        else:
            self.turns.privacy(False, time.monotonic())
            self._set_state(ConversationState.IDLE)

    def snapshot(self) -> ConversationSnapshot:
        with self._lock:
            return self._snapshot

    def current_face_intent(self, now: float) -> FaceIntent:
        state = self.snapshot().state
        if self._privacy or state is ConversationState.PRIVACY:
            return FaceIntent.privacy()
        if state is ConversationState.LISTENING:
            return FaceIntent(
                eye_openness=1.02,
                left_brow=0.06,
                right_brow=0.06,
                strength=0.25,
                priority=FacePriority.LISTENING,
                source="listening",
                expires_at=now + 0.2,
            )
        if state in {ConversationState.THINKING, ConversationState.TRANSCRIBING}:
            return FaceIntent(
                gaze_x=0.28,
                gaze_y=-0.28,
                eye_squint=0.12,
                left_brow=0.18,
                right_brow=-0.03,
                strength=0.45,
                priority=FacePriority.THINKING,
                source="thinking",
                expires_at=now + 0.2,
            )
        if state is ConversationState.ERROR:
            return FaceIntent(
                eye_openness=0.72,
                eye_squint=0.1,
                left_brow=-0.2,
                right_brow=-0.2,
                strength=0.5,
                priority=FacePriority.ERROR,
                source="error",
                expires_at=now + 0.2,
            )
        if self._plan is not None and self._plan.face_intent.expires_at >= now:
            priority = (
                FacePriority.SPEAKING
                if state is ConversationState.SPEAKING
                else FacePriority.NONVERBAL_REACTION
            )
            return replace(self._plan.face_intent, priority=priority)
        return FaceIntent(expires_at=now + 0.2)

    @property
    def current_plan(self) -> NonverbalPlan | None:
        with self._lock:
            return self._plan

    def consume_head_gesture(self) -> HeadGestureIntent:
        with self._lock:
            if time.monotonic() < self._pending_head_gesture_at:
                return HeadGestureIntent.NONE
            gesture = self._pending_head_gesture
            self._pending_head_gesture = HeadGestureIntent.NONE
            self._pending_head_gesture_at = float("inf")
            return gesture

    def close(self) -> None:
        self.stop_speaking()
        self.stop_listening()
        with self._condition:
            self._stop = True
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        if self._audio_warm_thread is not None:
            self._audio_warm_thread.join(timeout=1.0)
        self.orchestrator.provider.unload()
        if self.stt is not None:
            self.stt.unload()
        self.tts.unload()
        self.orchestrator.memory_store.close()

    def _on_audio(self, chunk: AudioChunk) -> None:
        with self._lock:
            if self._privacy or not self._capture_enabled:
                return
            activity = self.vad.process(chunk)
            self._pre_roll.append(chunk.samples)
            if activity.speech_started:
                self._audio_blocks = list(self._pre_roll)
            elif activity.active:
                self._audio_blocks.append(chunk.samples)
            if activity.speech_ended and self._audio_blocks:
                utterance = np.concatenate(self._audio_blocks)
                self._audio_blocks.clear()
                self._pre_roll.clear()
                self._capture_enabled = False
                if len(utterance) >= int(16000 * self.minimum_utterance_seconds):
                    self.submit_audio(utterance)
                else:
                    self.vad.reset()
                    self._capture_enabled = True

    def _work(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._stop or self._warmup or self._pending_text or self._pending_audio
                )
                if self._stop:
                    return
                if self._warmup:
                    self._warmup = False
                    warmup = True
                else:
                    warmup = False
                audio = self._pending_audio.popleft() if self._pending_audio else None
                text = self._pending_text.popleft() if audio is None and self._pending_text else ""
            if warmup:
                self.orchestrator.provider.load()
                self._set_state(ConversationState.IDLE)
                self._audio_warm_thread = Thread(
                    target=self._warm_audio,
                    name="vale-audio-warmup",
                    daemon=True,
                )
                self._audio_warm_thread.start()
                continue
            if self._privacy:
                continue
            try:
                if audio is not None:
                    text = self._transcribe(audio)
                    if not text:
                        self._set_state(ConversationState.LISTENING)
                        self._resume_capture()
                        continue
                self._respond(text)
            except Exception as exc:
                if self._cancel_turn.is_set() or self._privacy:
                    continue
                self.turns.transition(ConversationState.ERROR, time.monotonic(), str(exc), True)
                self._set_state(ConversationState.ERROR, error=f"{type(exc).__name__}: {exc}")
                self._resume_capture()

    def _warm_audio(self) -> None:
        """Preload slow audio providers without delaying text conversation."""
        if self.stt is not None:
            self.stt.load()
        self.tts.load()
        if not self._privacy:
            self._set_state(self.snapshot().state)

    def _transcribe(self, audio: np.ndarray) -> str:
        assert self.stt is not None
        self.turns.transition(
            ConversationState.TRANSCRIBING,
            time.monotonic(),
            "speech ended",
            force=True,
        )
        self._set_state(ConversationState.TRANSCRIBING)
        transcript = self.stt.transcribe(audio, 16000)
        return transcript.text.strip()

    def _respond(self, text: str) -> None:
        if self._cancel_turn.is_set() or self._privacy:
            return
        with self._lock:
            turn_generation = self._turn_generation
        now = time.monotonic()
        self.turns.transition(ConversationState.THINKING, now, "user turn", force=True)
        if self.gpu_arbiter is not None:
            self.gpu_arbiter.set_conversation_priority(True, self.llm_reserve_mb)
        self._set_state(ConversationState.THINKING, user_text=text, streaming_text="")
        try:
            with self._lock:
                packet = self._packet
            streamed: list[str] = []

            def on_token(token: str) -> None:
                if turn_generation != self._turn_generation or self._cancel_turn.is_set():
                    return
                streamed.append(token)
                visible = re.sub(
                    r"<think>.*?(?:</think>|$)",
                    "",
                    "".join(streamed),
                    flags=re.DOTALL | re.IGNORECASE,
                ).strip()
                self._set_state(
                    ConversationState.THINKING,
                    user_text=text,
                    streaming_text=visible,
                )

            response = self.orchestrator.process(text, packet, on_token)
            if (
                self._cancel_turn.is_set()
                or self._privacy
                or turn_generation != self._turn_generation
            ):
                return
            planned_at = time.monotonic()
            plan = self.nonverbal.plan(
                response.semantic_reaction,
                response.reaction_strength,
                response.gaze_intent,
                planned_at,
                user_engaged=packet.user_engaged,
                robot_state=packet.robot_state,
                motion_enabled=packet.motion_state == "ENABLED",
            )
            with self._lock:
                self._plan = plan
                self._pending_head_gesture = plan.head_gesture
                self._pending_head_gesture_at = planned_at + plan.head_delay_seconds
            tts_ready = self.tts.load().ready and bool(response.speech_text)
            if tts_ready:
                self.turns.transition(
                    ConversationState.SPEAKING,
                    time.monotonic(),
                    "response ready",
                    force=True,
                )
                self._set_state(
                    ConversationState.SPEAKING,
                    user_text=text,
                    response=response,
                    streaming_text="",
                )
                self.tts.speak(response.speech_text)
                if (
                    self._cancel_turn.is_set()
                    or self._privacy
                    or turn_generation != self._turn_generation
                ):
                    return
            final_state = (
                ConversationState.LISTENING
                if self.microphone is not None and self.microphone.health().ready
                else ConversationState.IDLE
            )
            self.turns.transition(final_state, time.monotonic(), "turn complete", force=True)
            self._set_state(final_state, user_text=text, response=response, streaming_text="")
        finally:
            if self.gpu_arbiter is not None:
                self.gpu_arbiter.set_conversation_priority(False)
            self._resume_capture()

    def _resume_capture(self) -> None:
        with self._lock:
            if self.microphone is not None and self.microphone.health().ready and not self._privacy:
                self.vad.reset()
                self._audio_blocks.clear()
                self._pre_roll.clear()
                self._capture_enabled = True

    def _set_state(
        self,
        state: ConversationState,
        user_text: str | None = None,
        response: object | None = None,
        streaming_text: str | None = None,
        error: str | None = None,
    ) -> None:
        from vale.conversation.models import CognitiveResponse

        with self._lock:
            previous = self._snapshot
            typed_response = (
                response if isinstance(response, CognitiveResponse) else previous.response
            )
            context = self.orchestrator.last_context
            self._snapshot = ConversationSnapshot(
                state=state,
                user_text=previous.user_text if user_text is None else user_text,
                response=typed_response,
                streaming_text=(
                    previous.streaming_text if streaming_text is None else streaming_text
                ),
                context_summary="" if context is None else context.debug_summary,
                model_health=self.orchestrator.provider.health(),
                llm_metrics=self.orchestrator.provider.metrics(),
                stt_status=(
                    "ACTIVE"
                    if state in {ConversationState.LISTENING, ConversationState.TRANSCRIBING}
                    else "MISSING"
                    if self.stt is None
                    else "READY"
                    if self.stt.health().ready
                    else "AVAILABLE"
                ),
                tts_status=(
                    "SPEAKING"
                    if state is ConversationState.SPEAKING and self.tts.health().ready
                    else "READY"
                    if self.tts.health().ready
                    else "TEXT FALLBACK"
                ),
                microphone_active=(self.microphone is not None and self.microphone.health().ready),
                memory_mode=self.orchestrator.memory_policy.mode,
                stt_latency_ms=0.0 if self.stt is None else self.stt.metrics().latency_ms,
                tts_latency_ms=self.tts.metrics().latency_ms,
                memory_retrieved_count=self.orchestrator.last_memory_retrieved_count,
                memory_written_count=self.orchestrator.last_memory_written_count,
                reaction_selected=(
                    "NO_REACTION" if self._plan is None else self._plan.semantic_intent.value
                ),
                error=error,
            )
