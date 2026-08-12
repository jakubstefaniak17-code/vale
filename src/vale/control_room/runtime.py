from __future__ import annotations

import importlib.util
import json
import os
import time
from collections import deque
from dataclasses import asdict, replace
from pathlib import Path
from threading import Event, RLock, Thread

import cv2
import numpy as np

from vale.audio.providers import (
    FasterWhisperSTTProvider,
    PiperSpeechSynthesisProvider,
    SoundDeviceAudioInputProvider,
    TextOnlySpeechSynthesisProvider,
)
from vale.audio.vad import EnergyVoiceActivityDetector
from vale.behavior.initiative import InitiativeContext, InitiativeController, InitiativeKind
from vale.behavior.presence import PresenceEngine
from vale.common.config import ValeConfig
from vale.control_room.events import EventBus
from vale.control_room.models import (
    ComputeMode,
    ConversationMessage,
    MemoryContext,
    Observation,
    PerformanceTelemetry,
    PersonState,
    ProviderLocation,
    ProviderState,
    RelationshipState,
    RuntimeSnapshot,
    SelfState,
    StageLatency,
    WorldState,
)
from vale.conversation.cloud_llm import OpenAICompatibleLanguageModelProvider
from vale.conversation.context import AssembledContext, ContextAssembler
from vale.conversation.local_llm import LlamaCppLanguageModelProvider
from vale.conversation.memory_policy import MemoryPolicy
from vale.conversation.models import ConversationSnapshot, ConversationState, DialogueTurn
from vale.conversation.nonverbal import NonverbalBehaviorPlanner
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.conversation.providers import LanguageModelProvider, UnavailableLanguageModelProvider
from vale.conversation.runtime import ConversationRuntime
from vale.embodiment.expression import ExpressionPlanner
from vale.embodiment.geometry import ArmGeometry
from vale.embodiment.joint_mapping import (
    DEFAULT_JOINT_MAPPING,
    JointAngleDomain,
    JointAngles,
)
from vale.embodiment.kinematics import (
    AttentionTarget,
    CameraAttentionProjector,
    HeadKinematics,
    HeadPoseSolver,
    SolverWeights,
)
from vale.embodiment.motion import TargetPose
from vale.memory.models import MemoryRecord, ObjectLastSeen
from vale.memory.presence_store import PresenceMemoryStore
from vale.memory.store import ConversationMemoryStore
from vale.personality.presence import PresenceProfile, presence_policy_prompt
from vale.scene.context import ConversationContextPacket
from vale.vision.camera import CameraSource
from vale.vision.face_detector import FaceDetection, build_face_detector
from vale.vision.worker import CameraVisionWorker

SCENARIOS = frozenset(
    {
        "USER_ENTERS_ROOM",
        "USER_LEAVES",
        "USER_SPEAKS",
        "USER_LOOKS_AT_VALE",
        "USER_LOOKS_AWAY",
        "SECOND_PERSON_ENTERS",
        "LOUD_SOUND",
        "NO_ACTIVITY",
        "USER_INTERRUPTS",
        "VALE_ERROR",
        "VALE_INITIATES",
    }
)


def _pose_dict(pose: TargetPose) -> dict[str, float]:
    return dict(zip(("j1", "j2", "j3", "j4"), pose.values(), strict=True))


def _number(value: object, default: float) -> float:
    if isinstance(value, (int, float, str)):
        return float(value)
    return default


class PresenceContextAssembler(ContextAssembler):
    def __init__(self, engine: PresenceEngine) -> None:
        super().__init__()
        self.engine = engine

    def assemble_fast(
        self,
        packet: ConversationContextPacket,
        user_text: str,
        dialogue: tuple[DialogueTurn, ...] = (),
        memories: tuple[MemoryRecord, ...] = (),
        last_seen: ObjectLastSeen | None = None,
    ) -> AssembledContext:
        base = super().assemble_fast(packet, user_text, dialogue, memories, last_seen)
        state = self.engine.internal
        policy = presence_policy_prompt(self.engine.profile)
        regulators = (
            "[CURRENT REGULATORS]\n"
            f"zaangażowanie={state.engagement:.2f}, "
            f"energia społeczna={state.social_energy:.2f}, "
            f"niepewność={state.uncertainty:.2f}. "
            "Nie opisuj tych liczb użytkownikowi; mają tylko modulować zachowanie."
        )
        return replace(
            base,
            system_prompt=(
                f"[IDENTITY AND VALUES]\n{policy}\n\n"
                f"{regulators}\n\n"
                "[RELATIONSHIP]\nTraktuj relację jako ciągłą, ale nie udawaj wspomnień, "
                "których nie ma w przekazanym kontekście.\n\n"
                f"[TURN POLICY]\n{base.system_prompt}"
            ),
        )


class ControlRoomRuntime:
    """Headless v0.9 product runtime observed by the browser Control Room."""

    def __init__(
        self,
        config: ValeConfig,
        camera_index: int,
        *,
        data_directory: str | Path = "data",
        profile_path: str | Path = "config/profiles/presence.yaml",
    ) -> None:
        self.config = config
        self.camera_index = camera_index
        self.data_directory = Path(data_directory)
        self.profile_path = Path(profile_path)
        self.events = EventBus()
        self._lock = RLock()
        self._stop = Event()
        self._thread: Thread | None = None
        self._latest_jpeg: bytes | None = None
        self._last_camera_render_key: tuple[float, bool, str | None] | None = None
        self._privacy = False
        self._sequence = 0
        self._scenario: tuple[str, float] | None = None
        self._last_seen_at: float | None = None
        self._last_detection_at: float | None = None
        self._awaiting_response = False
        self._turn_started_at: float | None = None
        self._last_conversation_state = ConversationState.IDLE
        self._messages: deque[ConversationMessage] = deque(maxlen=80)
        self._loop_times: deque[float] = deque(maxlen=120)
        self._camera_times: deque[float] = deque(maxlen=60)
        self._last_camera_timestamp = float("-inf")
        self._ui_fps = 0.0
        self._ui_render_ms = 0.0
        self._ui_renders_per_second = 0.0
        self._frame_time_variance_ms2 = 0.0
        self._dropped_frames = 0
        self._pose_error_deg = 0.0
        self._pose_stable = True
        self._relationship = RelationshipState()
        self._geometry = ArmGeometry()
        self._head_kinematics = HeadKinematics(self._geometry)
        self._head_solver = HeadPoseSolver(self._head_kinematics)
        self._camera_projector = CameraAttentionProjector(self._geometry)
        self._expression_planner = ExpressionPlanner()
        self._initiative = InitiativeController()
        self._last_interaction_at = time.monotonic()
        mode_value = os.environ.get("VALE_COMPUTE_MODE", "").strip()
        mode_path = self.data_directory / "compute_mode.txt"
        if not mode_value and mode_path.is_file():
            try:
                mode_value = mode_path.read_text(encoding="utf-8").strip()
            except OSError:
                mode_value = ""
        try:
            self._compute_mode = ComputeMode((mode_value or "HYBRID").upper())
        except ValueError:
            self._compute_mode = ComputeMode.HYBRID
        self._quiet_mode = os.environ.get("VALE_QUIET_MODE", "0").strip() == "1"
        self._profile = self._load_profile()
        self.presence = PresenceEngine(self._profile)
        self.presence_memory = PresenceMemoryStore(
            self.data_directory / "memory" / "presence.sqlite"
        )
        detector = build_face_detector(config.vision)
        camera = CameraSource(camera_index, config.app.frame_width, config.app.frame_height)
        self.vision = CameraVisionWorker(camera, detector)
        self._llm_location = ProviderLocation.DEGRADED
        provider = self._build_llm_provider()
        conversation_store = ConversationMemoryStore(
            self.data_directory / "memory" / "conversation.sqlite"
        )
        orchestrator = ConversationOrchestrator(
            provider,
            conversation_store,
            MemoryPolicy(conversation_store, config.conversation.memory_enabled),
            PresenceContextAssembler(self.presence),
            fast_text_mode=True,
        )
        stt, microphone = self._build_stt()
        tts = self._build_tts()
        self.conversation = ConversationRuntime(
            orchestrator,
            NonverbalBehaviorPlanner(),
            tts,
            stt,
            microphone,
            EnergyVoiceActivityDetector(
                config.conversation.vad_threshold_rms,
                end_blocks=max(10, round(config.conversation.vad_silence_seconds / 0.05)),
            ),
            minimum_utterance_seconds=config.conversation.minimum_utterance_seconds,
        )
        self._snapshot = RuntimeSnapshot(
            geometry=self._geometry,
            compute_mode=self._compute_mode,
            providers=self._provider_state(self.conversation.snapshot()),
        )
        self._session_path = self._new_session_path()

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.vision.start()
        self.conversation.start(load_model=True)
        self._thread = Thread(target=self._run, name="vale-v090-runtime", daemon=True)
        self._thread.start()
        self.events.publish("runtime.started", {"version": "0.9.2"})

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self.vision.close()
        self.conversation.close()
        self.presence_memory.close()
        self.events.publish("runtime.stopped", {})

    def snapshot(self) -> RuntimeSnapshot:
        with self._lock:
            return self._snapshot

    def camera_jpeg(self) -> bytes | None:
        with self._lock:
            return self._latest_jpeg

    def update_client_metrics(
        self,
        fps: float,
        render_ms: float,
        renders_per_second: float = 0.0,
        frame_time_variance_ms2: float = 0.0,
        dropped_frames: int = 0,
        pose_error_deg: float = 0.0,
        pose_stable: bool = True,
    ) -> None:
        with self._lock:
            self._ui_fps = max(0.0, min(240.0, float(fps)))
            self._ui_render_ms = max(0.0, min(1000.0, float(render_ms)))
            self._ui_renders_per_second = max(
                0.0, min(120.0, float(renders_per_second))
            )
            self._frame_time_variance_ms2 = max(0.0, min(10000.0, float(frame_time_variance_ms2)))
            self._dropped_frames = max(0, min(1_000_000, int(dropped_frames)))
            self._pose_error_deg = max(0.0, min(360.0, float(pose_error_deg)))
            self._pose_stable = bool(pose_stable)

    def solve_head_target(self, values: dict[str, object]) -> dict[str, object]:
        """Solve a synthetic or camera-derived BASE-frame attention target."""

        current_value = values.get("current", {})
        current_dict = current_value if isinstance(current_value, dict) else {}
        current = TargetPose(
            float(current_dict.get("j1", 0.0)),
            float(current_dict.get("j2", -8.0)),
            float(current_dict.get("j3", 25.0)),
            float(current_dict.get("j4", 30.0)),
        )
        solver = self._head_solver
        weights_value = values.get("weights", {})
        if isinstance(weights_value, dict):
            gaze = max(10.0, min(60.0, _number(weights_value.get("gaze"), 35.0)))
            movement = max(0.0, min(0.3, _number(weights_value.get("movement"), 0.08)))
            solver = HeadPoseSolver(
                self._head_kinematics,
                replace(SolverWeights(), gaze=gaze, movement=movement),
            )
        mode = str(values.get("mode", "preset")).lower()
        if mode == "camera":
            target = self._camera_projector.project(
                _number(values.get("x"), 0.0),
                _number(values.get("y"), 0.0),
                depth_m=_number(values.get("depth_m"), 0.85),
                confidence=_number(values.get("confidence"), 1.0),
            )
        elif mode == "point":
            target = AttentionTarget(
                (
                    _number(values.get("x"), 0.215617187),
                    _number(values.get("y"), -0.95),
                    _number(values.get("z"), 0.568180191),
                ),
                source="SYNTHETIC",
                label=str(values.get("label", "CUSTOM")),
            )
        elif mode == "neutral":
            solution = solver.solve_neutral(current)
            return self._motion_solution_payload(solution)
        elif mode == "home":
            pose = solver.mechanical_home
            target = AttentionTarget.preset("CENTER")
            head = self._head_kinematics.forward(pose)
            logical = JointAngles.from_degrees(JointAngleDomain.LOGICAL, pose)
            urdf = DEFAULT_JOINT_MAPPING.logical_to_urdf(logical)
            hardware = DEFAULT_JOINT_MAPPING.urdf_to_hardware(urdf)
            return {
                "mode": "MECHANICAL_HOME",
                "logical_angles_deg": _pose_dict(pose),
                "urdf_angles_deg": _pose_dict(urdf.degrees()),
                "hardware_angles_deg": _pose_dict(hardware.degrees()),
                "head_pose": asdict(head),
                "target": asdict(target),
                "why": "Official mechanical/URDF home; distinct from VALE neutral head pose.",
                "converged": True,
            }
        else:
            target = AttentionTarget.preset(str(values.get("preset", "CENTER")))
        solution = solver.solve(target, current=current)
        return self._motion_solution_payload(solution)

    @staticmethod
    def _motion_solution_payload(solution: object) -> dict[str, object]:
        from vale.embodiment.kinematics import HeadPoseSolution

        if not isinstance(solution, HeadPoseSolution):
            raise TypeError("Expected HeadPoseSolution")
        logical = JointAngles.from_degrees(
            JointAngleDomain.LOGICAL, solution.logical_angles_deg
        )
        urdf = DEFAULT_JOINT_MAPPING.logical_to_urdf(logical)
        hardware = DEFAULT_JOINT_MAPPING.urdf_to_hardware(urdf)
        payload = solution.to_dict()
        payload["mode"] = "HEAD_POSE_SOLVER"
        payload["urdf_angles_deg"] = _pose_dict(urdf.degrees())
        payload["hardware_angles_deg"] = _pose_dict(hardware.degrees())
        return payload

    def submit_text(self, text: str) -> bool:
        cleaned = text.strip()
        if not cleaned:
            return False
        current = self.conversation.snapshot().state
        if current in {
            ConversationState.THINKING,
            ConversationState.TRANSCRIBING,
            ConversationState.SPEAKING,
        }:
            self.conversation.stop_speaking()
            self.events.publish("conversation.barge_in", {"previous": current.value})
        accepted = self.conversation.submit_text(cleaned)
        if accepted:
            now = time.time()
            with self._lock:
                self._messages.append(ConversationMessage("user", cleaned, now))
                self._awaiting_response = True
                self._turn_started_at = time.perf_counter()
                self._last_interaction_at = time.monotonic()
            self.events.publish("conversation.user", {"text": cleaned})
            self._log("conversation.user", {"text": cleaned})
        return accepted

    def toggle_microphone(self, active: bool) -> dict[str, object]:
        if active:
            health = self.conversation.start_listening()
        else:
            self.conversation.stop_listening()
            health = self.conversation.snapshot().model_health
        payload = {"active": active and health.ready, "detail": health.detail}
        self.events.publish("microphone.changed", payload)
        return payload

    def stop_response(self) -> None:
        self.conversation.stop_speaking()
        self.events.publish("conversation.interrupted", {})

    def set_privacy(self, active: bool) -> None:
        self._privacy = active
        self.conversation.set_privacy(active)
        self.events.publish("privacy.changed", {"active": active})
        self._log("privacy.changed", {"active": active})

    def trigger_scenario(self, name: str, text: str = "") -> None:
        normalized = name.strip().upper()
        if normalized not in SCENARIOS:
            raise ValueError(f"Unsupported scenario: {name}")
        self._scenario = (normalized, time.monotonic() + 3.0)
        if normalized == "USER_SPEAKS" and text.strip():
            self.submit_text(text)
        elif normalized == "USER_INTERRUPTS":
            self.stop_response()
        elif normalized == "VALE_INITIATES":
            self._start_initiative()
        self.events.publish("scenario.triggered", {"name": normalized, "text": text})
        self._log("scenario.triggered", {"name": normalized})

    def profile(self) -> PresenceProfile:
        return self.presence.profile

    def compute_mode(self) -> ComputeMode:
        return self._compute_mode

    def set_compute_mode(self, mode: str) -> ComputeMode:
        selected = ComputeMode(mode.strip().upper())
        self._compute_mode = selected
        self.data_directory.mkdir(parents=True, exist_ok=True)
        (self.data_directory / "compute_mode.txt").write_text(
            selected.value + "\n", encoding="utf-8"
        )
        self.events.publish("compute_mode.changed", {"mode": selected.value})
        self._log("compute_mode.changed", {"mode": selected.value})
        return selected

    def _start_initiative(self) -> bool:
        now = time.monotonic()
        decision = self._initiative.decide(
            InitiativeContext(
                now=now,
                person_present=True,
                conversation_active=self.conversation.snapshot().state
                not in {ConversationState.IDLE, ConversationState.INTERRUPTED},
                privacy=self._privacy,
                quiet_mode=self._quiet_mode,
                seconds_since_interaction=max(60.0, now - self._last_interaction_at),
                novelty=0.9,
                relevance=0.8,
                opportunity=0.9,
                relationship=self._relationship.familiarity,
            ),
            commit=True,
        )
        if decision.kind is not InitiativeKind.VERBAL or not decision.prompt:
            return False
        accepted = self.conversation.submit_text(decision.prompt)
        if accepted:
            with self._lock:
                self._awaiting_response = True
                self._turn_started_at = time.perf_counter()
            self.events.publish("initiative.started", {"kind": decision.kind.value})
            self._log("initiative.started", {"kind": decision.kind.value})
        return accepted

    def update_profile(self, values: dict[str, object]) -> PresenceProfile:
        profile = self.presence.profile.with_updates(values)
        self.presence.set_profile(profile)
        self.events.publish("personality.changed", values)
        return profile

    def reset_profile(self) -> PresenceProfile:
        profile = PresenceProfile()
        self.presence.set_profile(profile)
        self.events.publish("personality.reset", {})
        return profile

    def save_profile(self) -> None:
        self.presence.profile.save(self.profile_path)
        self.events.publish("personality.saved", {"path": str(self.profile_path)})

    def load_profile(self) -> PresenceProfile:
        profile = self._load_profile()
        self.presence.set_profile(profile)
        self.events.publish("personality.loaded", {"path": str(self.profile_path)})
        return profile

    def _run(self) -> None:
        while not self._stop.wait(0.025):
            loop_started = time.perf_counter()
            vision = self.vision.snapshot()
            now_monotonic = time.monotonic()
            self._loop_times.append(now_monotonic)
            if vision.camera_active and vision.timestamp > self._last_camera_timestamp:
                self._camera_times.append(vision.timestamp)
                self._last_camera_timestamp = vision.timestamp
            observation = self._observation(vision.detection, vision.timestamp)
            forced = self._active_scenario()
            if forced is not None:
                observation = self._scenario_observation(forced, observation)
            packet = ConversationContextPacket(
                timestamp=time.monotonic(),
                person_present=observation.person_present,
                visible_objects=(),
                active_interactions=(),
                recent_changes=(() if forced is None else (forced,)),
                attention_target_id=observation.track_id,
                privacy_active=self._privacy,
                user_engaged=bool(observation.person_present),
                robot_state=self.conversation.snapshot().state.value,
                confidence=observation.confidence,
                uncertainty=(
                    "low"
                    if observation.confidence >= 0.75
                    else "medium"
                    if observation.confidence >= 0.45
                    else "high"
                ),
            )
            self.conversation.update_world(packet)
            conversation = self.conversation.snapshot()
            self._capture_response(conversation)
            behavior_started = time.perf_counter()
            internal, social, plan, embodiment, trace = self.presence.evaluate(
                observation, conversation, self._privacy, forced
            )
            expression = self._expression_planner.plan(
                embodiment.body_pose.value,
                embodiment.face_state.value,
                embodiment.motion_style.value,
                conversation.state.value,
                embodiment.gaze.type.value,
                embodiment.gaze.x,
                embodiment.gaze.y,
            )
            behavior_latency = (time.perf_counter() - behavior_started) * 1000.0
            camera_active = vision.camera_active and not self._privacy
            degraded = self._degraded_reasons(vision.error, conversation)
            person = PersonState(
                observation.person_present,
                observation.track_id,
                (
                    "ABSENT"
                    if not observation.person_present
                    else "LOOKING"
                    if observation.looking_toward_vale
                    else "PRESENT"
                ),
                "CONVERSATION" if social.conversation_active else "IDLE",
                observation.last_seen_at,
            )
            self_state = SelfState(
                runtime="DEGRADED" if degraded else "READY",
                privacy=self._privacy,
                camera_active=camera_active,
                microphone_active=conversation.microphone_active,
                degraded_reasons=degraded,
            )
            world = WorldState(
                time.time(),
                observation,
                person,
                social,
                self_state,
                self._relationship,
            )
            metrics = conversation.llm_metrics
            end_to_end = (
                0.0
                if self._turn_started_at is None
                else (time.perf_counter() - self._turn_started_at) * 1000.0
            )
            latency = StageLatency(
                vision_latency_ms=(time.monotonic() - vision.timestamp) * 1000.0,
                stt_latency_ms=conversation.stt_latency_ms,
                memory_latency_ms=0.0,
                behavior_latency_ms=behavior_latency,
                llm_first_token_latency_ms=metrics.time_to_first_token_ms,
                llm_total_latency_ms=metrics.total_latency_ms,
                tts_latency_ms=conversation.tts_latency_ms,
                end_to_end_latency_ms=end_to_end,
            )
            memory = MemoryContext(
                (),
                conversation.memory_retrieved_count,
                conversation.memory_written_count,
            )
            self._sequence += 1
            performance = PerformanceTelemetry(
                runtime_loop_hz=_rate(self._loop_times),
                cognitive_event_hz=4.0,
                camera_fps=25.0 if camera_active else 0.0,
                camera_source_fps=_rate(self._camera_times),
                ui_fps=self._ui_fps,
                ui_render_ms=self._ui_render_ms,
                ui_renders_per_second=self._ui_renders_per_second,
                frame_time_variance_ms2=self._frame_time_variance_ms2,
                dropped_frames=self._dropped_frames,
                pose_error_deg=self._pose_error_deg,
                pose_stable=self._pose_stable,
            )
            updated = RuntimeSnapshot(
                sequence=self._sequence,
                world=world,
                internal=internal,
                memory=memory,
                behavior=plan,
                embodiment=embodiment,
                expression=expression,
                geometry=self._geometry,
                trace=trace,
                latency=latency,
                providers=self._provider_state(conversation),
                performance=performance,
                conversation=tuple(self._messages),
                streaming_text=conversation.streaming_text,
                compute_mode=self._compute_mode,
            )
            camera_render_key = (vision.timestamp, camera_active, vision.error)
            if camera_render_key != self._last_camera_render_key:
                jpeg = self._render_camera(
                    vision.frame,
                    vision.detection,
                    camera_active,
                    vision.error,
                    self._privacy,
                )
                self._last_camera_render_key = camera_render_key
            else:
                jpeg = self.camera_jpeg()
            with self._lock:
                encoded_size = len(
                    json.dumps(updated.to_dict(), ensure_ascii=False).encode("utf-8")
                )
                final_snapshot = replace(
                    updated,
                    performance=replace(performance, snapshot_bytes=encoded_size),
                )
                self._snapshot = final_snapshot
                self._latest_jpeg = jpeg
            if self._sequence % 9 == 0:
                self.events.publish("state", final_snapshot.to_dict())
            elapsed = (time.perf_counter() - loop_started) * 1000.0
            if elapsed > 100.0:
                self._log("runtime.slow_tick", {"latency_ms": round(elapsed, 2)})

    def _capture_response(self, snapshot: ConversationSnapshot) -> None:
        state_changed = snapshot.state is not self._last_conversation_state
        if state_changed:
            self.events.publish(
                "conversation.state",
                {"from": self._last_conversation_state.value, "to": snapshot.state.value},
            )
            self._last_conversation_state = snapshot.state
        if not self._awaiting_response or snapshot.response is None:
            return
        if snapshot.state not in {ConversationState.SPEAKING, ConversationState.IDLE}:
            return
        text = snapshot.response.speech_text.strip()
        if not text:
            return
        now = time.time()
        with self._lock:
            self._messages.append(ConversationMessage("vale", text, now))
            self._awaiting_response = False
            self._relationship = replace(
                self._relationship,
                familiarity=min(1.0, self._relationship.familiarity + 0.01),
                shared_interactions=self._relationship.shared_interactions + 1,
                last_interaction_at=now,
            )
            self._turn_started_at = None
            self._last_interaction_at = time.monotonic()
        self.events.publish("conversation.vale", {"text": text})
        self._log("conversation.vale", {"text": text})

    def _observation(self, detection: FaceDetection | None, timestamp: float) -> Observation:
        if self._privacy:
            return Observation(timestamp=timestamp, source="privacy")
        if detection is None:
            return Observation(
                timestamp=timestamp,
                source="camera",
                last_seen_at=self._last_seen_at,
            )
        now = time.monotonic()
        self._last_seen_at = now
        self._last_detection_at = now
        center = (
            detection.observation.center_x_normalized,
            detection.observation.center_y_normalized,
        )
        return Observation(
            timestamp=timestamp,
            source=f"camera:{detection.source}",
            person_present=True,
            confidence=0.82,
            bounding_box=(detection.x, detection.y, detection.width, detection.height),
            center=center,
            looking_toward_vale=abs(center[0]) < 0.35 and abs(center[1]) < 0.35,
            track_id="person-1",
            last_seen_at=now,
        )

    def _active_scenario(self) -> str | None:
        if self._scenario is None:
            return None
        name, expires = self._scenario
        if time.monotonic() > expires:
            self._scenario = None
            return None
        return name

    @staticmethod
    def _scenario_observation(name: str, current: Observation) -> Observation:
        if name in {"USER_ENTERS_ROOM", "USER_LOOKS_AT_VALE", "USER_SPEAKS"}:
            return Observation(
                timestamp=time.monotonic(),
                source="scenario",
                person_present=True,
                confidence=0.95,
                center=(0.0, 0.0),
                looking_toward_vale=True,
                track_id="scenario-person-1",
                last_seen_at=time.monotonic(),
                event=name,
            )
        if name in {"USER_LEAVES", "NO_ACTIVITY"}:
            return Observation(timestamp=time.monotonic(), source="scenario", event=name)
        if name == "USER_LOOKS_AWAY":
            return replace(current, looking_toward_vale=False, event=name)
        return replace(current, event=name)

    @staticmethod
    def _render_camera(
        frame: np.ndarray | None,
        detection: FaceDetection | None,
        active: bool,
        error: str | None,
        privacy: bool = False,
    ) -> bytes | None:
        if frame is None:
            frame = np.zeros((360, 640, 3), dtype=np.uint8)
            cv2.putText(
                frame,
                "CAMERA OFFLINE",
                (32, 170),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (210, 210, 210),
                2,
                cv2.LINE_AA,
            )
            cv2.putText(
                frame,
                (error or "text mode remains available")[:65],
                (32, 205),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (120, 130, 145),
                1,
                cv2.LINE_AA,
            )
        else:
            frame = frame.copy()
        if privacy:
            frame[:] = 0
            cv2.putText(
                frame,
                "CAMERA PRIVACY",
                (32, frame.shape[0] // 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (185, 185, 195),
                2,
                cv2.LINE_AA,
            )
        elif active and detection is not None:
            x, y, width, height = detection.x, detection.y, detection.width, detection.height
            cv2.rectangle(frame, (x, y), (x + width, y + height), (115, 236, 183), 2)
            cv2.putText(
                frame,
                "person-1",
                (x, max(22, y - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (115, 236, 183),
                2,
                cv2.LINE_AA,
            )
        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
        return bytes(encoded) if ok else None

    def _build_llm_provider(self) -> LanguageModelProvider:
        requested = os.environ.get("VALE_LLM_PROVIDER", "auto").strip().casefold()
        api_key = os.environ.get("VALE_LLM_API_KEY", "").strip()
        cloud_model = os.environ.get("VALE_LLM_MODEL", "").strip()
        if self._compute_mode is ComputeMode.LOCAL:
            requested = "local"
        elif self._compute_mode is ComputeMode.QUALITY and requested == "auto" and api_key:
            requested = "cloud"
        if requested in {"cloud", "openai", "openai-compatible"} and api_key:
            self._llm_location = ProviderLocation.CLOUD
            return OpenAICompatibleLanguageModelProvider(
                api_key,
                cloud_model,
                os.environ.get("VALE_LLM_BASE_URL", "https://api.openai.com/v1"),
                maximum_response_tokens=self.config.conversation.maximum_response_tokens,
            )
        model_path = Path(self.config.conversation.model_path)
        if (
            requested not in {"disabled", "cloud"}
            and model_path.is_file()
            and importlib.util.find_spec("llama_cpp") is not None
        ):
            self._llm_location = ProviderLocation.LOCAL
            return LlamaCppLanguageModelProvider(
                model_path,
                self.config.conversation.context_tokens,
                self.config.conversation.gpu_layers,
                self.config.conversation.maximum_response_tokens,
                self.config.conversation.temperature,
            )
        self._llm_location = ProviderLocation.DEGRADED
        detail = (
            "Cloud provider selected but VALE_LLM_API_KEY is missing"
            if requested == "cloud"
            else "Local conversation model is missing; run 1_SETUP_VALE.bat"
        )
        return UnavailableLanguageModelProvider(detail)

    def _build_stt(
        self,
    ) -> tuple[FasterWhisperSTTProvider | None, SoundDeviceAudioInputProvider | None]:
        path = Path(self.config.conversation.stt_model_path)
        if (
            self.config.conversation.voice_enabled
            and path.exists()
            and importlib.util.find_spec("faster_whisper") is not None
            and importlib.util.find_spec("sounddevice") is not None
        ):
            return (
                FasterWhisperSTTProvider(
                    path,
                    self.config.conversation.stt_device,
                    self.config.conversation.stt_compute_type,
                ),
                SoundDeviceAudioInputProvider(self.config.conversation.microphone_sample_rate),
            )
        return None, None

    def _build_tts(self) -> PiperSpeechSynthesisProvider | TextOnlySpeechSynthesisProvider:
        path = Path(self.config.conversation.tts_model_path)
        if (
            self.config.conversation.voice_enabled
            and path.is_file()
            and importlib.util.find_spec("piper") is not None
        ):
            return PiperSpeechSynthesisProvider(path)
        return TextOnlySpeechSynthesisProvider()

    def _provider_state(self, conversation: ConversationSnapshot) -> ProviderState:
        stt = (
            ProviderLocation.LOCAL
            if conversation.stt_status in {"READY", "ACTIVE"}
            else ProviderLocation.DEGRADED
        )
        tts = (
            ProviderLocation.LOCAL
            if conversation.tts_status in {"READY", "SPEAKING"}
            else ProviderLocation.DEGRADED
        )
        details = tuple(
            item
            for item in (
                conversation.model_health.detail,
                None if stt is ProviderLocation.LOCAL else "STT: text input available",
                None if tts is ProviderLocation.LOCAL else "TTS: text output available",
            )
            if item
        )
        return ProviderState(
            llm=self._llm_location,
            vision=ProviderLocation.LOCAL,
            stt=stt,
            tts=tts,
            memory=ProviderLocation.LOCAL,
            details=details,
        )

    @staticmethod
    def _degraded_reasons(
        vision_error: str | None, conversation: ConversationSnapshot
    ) -> tuple[str, ...]:
        reasons: list[str] = []
        if vision_error:
            reasons.append(f"CAMERA: {vision_error}")
        if not conversation.model_health.ready:
            reasons.append(f"LLM: {conversation.model_health.detail}")
        if conversation.stt_status == "MISSING":
            reasons.append("STT: text input remains available")
        if conversation.tts_status == "TEXT FALLBACK":
            reasons.append("TTS: text output remains available")
        return tuple(reasons)

    def _load_profile(self) -> PresenceProfile:
        try:
            return (
                PresenceProfile.load(self.profile_path)
                if self.profile_path.is_file()
                else PresenceProfile()
            )
        except (OSError, ValueError, TypeError):
            return PresenceProfile()

    def _new_session_path(self) -> Path:
        directory = self.data_directory / "sessions"
        directory.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        return directory / f"vale-v090-{stamp}.jsonl"

    def _log(self, event_type: str, payload: dict[str, object]) -> None:
        record = {"timestamp": time.time(), "type": event_type, "payload": payload}
        with self._session_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def _rate(samples: deque[float]) -> float:
    if len(samples) < 2:
        return 0.0
    elapsed = samples[-1] - samples[0]
    return 0.0 if elapsed <= 0.0 else (len(samples) - 1) / elapsed
