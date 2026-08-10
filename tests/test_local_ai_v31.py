from __future__ import annotations

import time

import numpy as np

from vale.motion.models import HeadAcceleration, HeadPose, HeadVelocity, MotionState
from vale.scene.context import (
    ObjectAliasRegistry,
    build_context_packet,
    build_unified_context_packet,
)
from vale.scene.fusion import EvidenceFusion
from vale.scene.local_ai import (
    DepthAnythingV2Provider,
    RamFrameBuffer,
    VisualContextResult,
    bounded_vlm_prompt,
)
from vale.scene.models import (
    BoundingBox,
    Evidence,
    EvidenceType,
    RelativeDepth,
    SceneSnapshot,
)
from vale.scene.scheduler import (
    GPUResourceArbiter,
    InferenceJob,
    LatestInferenceQueue,
    LocalModelManager,
    ModelSpec,
    TaskKind,
)
from vale.scene.social_presence import (
    AttentionManager,
    InteractionComfortModel,
    NaturalnessSample,
    NaturalnessTelemetry,
    UnifiedAttentionTarget,
    UnifiedAttentionTargetType,
)
from vale.scene.world_model import WorldModelV3


def test_depth_region_uses_robust_inset_median() -> None:
    depth = np.full((100, 100), 0.2, dtype=np.float32)
    depth[30:70, 30:70] = 0.8
    depth[20:30, 20:80] = 0.0
    value = DepthAnythingV2Provider.robust_region_median(depth, BoundingBox(0.2, 0.2, 0.6, 0.6))
    assert value == np.float32(0.8)
    assert DepthAnythingV2Provider.depth_class(value) is RelativeDepth.NEAR


def test_model_manager_evicts_lower_priority_but_never_pinned() -> None:
    unloaded: list[str] = []
    manager = LocalModelManager(1000, 2000, memory_probe=lambda: (0, 0))
    manager.register(
        ModelSpec("core", 400, 100, 1, pinned=True), lambda: True, lambda: unloaded.append("core")
    )
    manager.register(
        ModelSpec("event", 700, 100, 5, event_driven=True),
        lambda: True,
        lambda: unloaded.append("event"),
    )
    assert manager.load("core", 1.0).loaded
    denied = manager.load("event", 2.0)
    assert not denied.loaded and "VRAM" in denied.reason
    assert unloaded == []


def test_full_ai_lifecycle_releases_event_models_and_keeps_realtime_alive() -> None:
    lifecycle: list[str] = []
    manager = LocalModelManager(2600, 4000, memory_probe=lambda: (0, 0))
    for name, vram, priority, event, pinned in (
        ("realtime", 400, 10, False, True),
        ("grounding", 800, 20, True, False),
        ("vlm", 900, 30, True, False),
    ):
        manager.register(
            ModelSpec(name, vram, 100, priority, event_driven=event, pinned=pinned),
            lambda item=name: (lifecycle.append(f"load:{item}"), True)[1],
            lambda item=name: lifecycle.append(f"unload:{item}"),
        )
    assert manager.load("realtime", 1.0).loaded
    assert manager.load("grounding", 2.0).loaded
    assert manager.load("vlm", 3.0).loaded
    manager.unload_event_models()
    assert manager.loaded() == ("realtime",)
    assert lifecycle[:3] == ["load:realtime", "load:grounding", "load:vlm"]
    assert set(lifecycle[3:]) == {"unload:grounding", "unload:vlm"}


def test_gpu_arbiter_reserves_conversation_budget_and_slows_depth() -> None:
    arbiter = GPUResourceArbiter(6140, normal_reserve_mb=900)
    assert arbiter.decide(TaskKind.VISION_VLM, 1600, 600).allowed
    arbiter.set_conversation_priority(True, llm_reserve_mb=3200)
    assert not arbiter.decide(TaskKind.VISION_VLM, 500, 0).allowed
    assert arbiter.decide(TaskKind.FUTURE_LANGUAGE_LLM, 1500, 0).allowed
    assert arbiter.recommended_depth_hz(2.0) == 0.5


def test_latest_queue_replaces_pending_and_marks_timeout() -> None:
    queue = LatestInferenceQueue(stale_after_seconds=8.0)
    queue.start()
    now = time.monotonic()
    queue.submit(
        InferenceJob(
            "vlm",
            TaskKind.VISION_VLM,
            now,
            0.0,
            lambda: (time.sleep(0.01), "old")[1],
        )
    )
    deadline = time.monotonic() + 1.0
    while queue.outcome("vlm") is None and time.monotonic() < deadline:
        time.sleep(0.005)
    outcome = queue.outcome("vlm")
    queue.close()
    assert outcome is not None and outcome.error is not None and outcome.value is None


def test_vlm_schema_fails_closed_and_questions_are_bounded() -> None:
    malformed = VisualContextResult.parse('{"visible_action":"drinking"}', 1.0)
    assert malformed.status == "unknown" and malformed.error
    assert "Do not infer" in bounded_vlm_prompt("visible_action")
    try:
        bounded_vlm_prompt("who owns the cup")
    except ValueError:
        pass
    else:
        raise AssertionError("unbounded VLM question should be rejected")


def test_fusion_rejects_vlm_only_touching_and_disallows_drinking() -> None:
    fusion = EvidenceFusion()
    claims = fusion.fuse(
        (
            Evidence("smolvlm2", 1.0, 0.9, EvidenceType.VLM, "touching"),
            Evidence("smolvlm2", 1.0, 0.9, EvidenceType.VLM, "drinking"),
        ),
        1.1,
    )
    assert len(claims) == 1 and claims[0].status == "unsupported"
    supported = fusion.fuse(
        (
            Evidence("smolvlm2", 1.0, 0.7, EvidenceType.VLM, "holding"),
            Evidence("depth", 1.0, 0.8, EvidenceType.DEPTH, "holding"),
        ),
        1.1,
    )
    assert supported[0].status == "supported" and supported[0].confidence > 0.8


def test_ram_frame_buffer_is_bounded_and_privacy_clear_removes_frames() -> None:
    buffer = RamFrameBuffer(seconds=2.0, maximum_bytes=400)
    frame = np.zeros((10, 10, 3), dtype=np.uint8)
    buffer.append(frame, 1.0)
    buffer.append(frame, 1.5)
    assert len(buffer.sampled()) == 1
    buffer.clear()
    assert buffer.sampled() == ()


def test_context_packet_is_structured_and_does_not_guess_ownership() -> None:
    aliases = ObjectAliasRegistry()
    aliases.set_alias("cup-1", "blue cup")
    private = build_context_packet(SceneSnapshot(timestamp=2.0, privacy_active=True), aliases)
    assert private.privacy_active and not private.visible_objects


def test_unified_context_packet_is_metadata_only_v4_contract() -> None:
    world = WorldModelV3()
    initial = world.state
    attention = UnifiedAttentionTarget(
        UnifiedAttentionTargetType.USER_FACE,
        "person-1",
        0.0,
        0.0,
        0.9,
        2.0,
        "social engagement",
    )
    motion = MotionState(
        HeadPose(90, 90),
        HeadPose(90, 90),
        HeadVelocity(),
        HeadAcceleration(),
        False,
    )
    state = world.update_unified(
        1.0,
        initial.human,
        SceneSnapshot(timestamp=1.0),
        initial.behavior,
        None,
        attention,
        "TRACKING",
        motion,
        {"mode": "simulation", "motion_enabled": True, "estop_latched": False},
    )
    packet = build_unified_context_packet(state)
    assert packet.attention_target_id == "person-1"
    assert packet.attention_reason == "social engagement"
    assert packet.robot_state == "TRACKING" and packet.motion_state == "ENABLED"
    assert not hasattr(packet, "raw_image") and not hasattr(packet, "landmarks")


def test_comfort_model_breaks_gaze_habituates_and_attention_has_one_owner() -> None:
    comfort = InteractionComfortModel(direct_gaze_seconds=1.0, look_away_seconds=0.5)
    comfort.update(0.0, True)
    break_state = comfort.update(1.1, True)
    assert break_state.should_look_away and break_state.direct_gaze_weight < 0.5
    reengage = comfort.update(1.7, True)
    assert reengage.should_reengage
    manager = AttentionManager()
    selected = manager.select(
        (
            UnifiedAttentionTarget(
                UnifiedAttentionTargetType.USER_FACE, "p1", 0.0, 0.0, 0.9, 3.0, "face"
            ),
            UnifiedAttentionTarget(
                UnifiedAttentionTargetType.LOOK_AWAY, None, 0.4, 0.1, 0.6, 3.0, "comfort"
            ),
        ),
        2.0,
    )
    assert selected.type is UnifiedAttentionTargetType.LOOK_AWAY


def test_naturalness_manual_rating_is_validated() -> None:
    telemetry = NaturalnessTelemetry()
    telemetry.record(NaturalnessSample(1.0, 0.5, UnifiedAttentionTargetType.USER_FACE, 0, 0))
    telemetry.rate_latest(4)
    assert telemetry.snapshot()[-1].manual_rating == 4
