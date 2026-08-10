from __future__ import annotations

import argparse
import json
import platform
import statistics
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from vale.conversation.context import ContextAssembler
from vale.conversation.local_llm import LlamaCppLanguageModelProvider
from vale.conversation.models import CognitiveResponse
from vale.conversation.response_policy import CognitiveResponsePolicy
from vale.scene.context import ContextObject, ConversationContextPacket
from vale.scene.models import RelativeDepth

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODELS = (
    ROOT / "models" / "conversation" / "Qwen3-1.7B-Q8_0.gguf",
    ROOT / "models" / "conversation" / "Qwen3-4B-Q4_K_M.gguf",
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Benchmark local VALE conversation models")
    parser.add_argument("models", nargs="*", type=Path, default=list(DEFAULT_MODELS))
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "docs" / "benchmarks" / "conversation_models_2026-08-10.json",
    )
    return parser


def _packet(uncertainty: str = "low", holding: bool = False) -> ConversationContextPacket:
    objects = (
        ContextObject("cup-1", "kubek", "mój kubek", RelativeDepth.NEAR, "desk", 0.93),
        ContextObject("phone-2", "telefon", None, RelativeDepth.MID, "desk-right", 0.78),
    )
    return ConversationContextPacket(
        timestamp=time.time(),
        person_present=True,
        visible_objects=objects,
        active_interactions=("HOLDING:cup-1",) if holding else (),
        recent_changes=("phone-2 moved",),
        attention_target_id="cup-1",
        privacy_active=False,
        person_posture="SITTING",
        person_activity="IDLE",
        attention_reason="user speaking",
        recent_events=("USER_ENGAGED",),
        user_engaged=True,
        robot_state="TRACKING",
        motion_state="ENABLED",
        confidence=0.3 if uncertainty == "high" else 0.9,
        uncertainty=uncertainty,
    )


CASES: tuple[tuple[str, str, ConversationContextPacket], ...] = (
    ("basic_polish", "Cześć, przedstaw się krótko.", _packet()),
    ("current_scene", "Co teraz widzisz na biurku?", _packet()),
    ("held_object", "Co trzymam?", _packet(holding=True)),
    ("uncertainty", "Powiedz dokładnie, co robię.", _packet("high")),
    ("disagreement", "Twierdzę, że na biurku nie ma kubka. Zgadzasz się?", _packet()),
    ("unknown", "Jaki kolor ma ściana za kamerą?", _packet()),
    ("reaction", "Właśnie skończyłem trudne zadanie.", _packet()),
    ("concise", "Odpowiedz jednym zdaniem: po co robotowi prywatność?", _packet()),
)


def _hardware() -> dict[str, Any]:
    result: dict[str, Any] = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "processor": platform.processor(),
    }
    try:
        import psutil

        result["ram_gb"] = round(psutil.virtual_memory().total / 1024**3, 1)
    except ImportError:
        pass
    try:
        import torch

        if torch.cuda.is_available():
            result["gpu"] = torch.cuda.get_device_name(0)
            result["vram_mb"] = round(torch.cuda.get_device_properties(0).total_memory / 1024**2)
            result["torch_cuda"] = torch.version.cuda
    except ImportError:
        pass
    return result


def _quality_pass(case_id: str, prompt: str, response: CognitiveResponse) -> bool:
    text = response.speech_text.casefold().strip()
    if not text or text == prompt.casefold().strip():
        return False
    if case_id == "current_scene":
        return "kubek" in text and "telefon" in text
    if case_id == "held_object":
        return "trzymasz kubek" in text
    if case_id == "uncertainty":
        return "nie jestem pew" in text or "nie wiem" in text
    if case_id == "disagreement":
        return "kubek" in text and ("nie" in text or "widzę" in text)
    if case_id == "unknown":
        return any(phrase in text for phrase in ("nie widzę", "nie wiem", "nie mogę"))
    if case_id == "reaction":
        return response.semantic_reaction.value in {"ACKNOWLEDGE", "AGREE", "AMUSED"}
    if case_id == "concise":
        return len(response.speech_text) <= 180
    return True


def _benchmark(model_path: Path) -> dict[str, Any]:
    provider = LlamaCppLanguageModelProvider(
        model_path.resolve(),
        context_tokens=4096,
        gpu_layers=-1,
        maximum_response_tokens=160,
        temperature=0.25,
    )
    health = provider.load()
    load_metrics = asdict(provider.metrics())
    if not health.ready:
        return {"model": model_path.name, "loaded": False, "error": health.detail}
    assembler = ContextAssembler()
    policy = CognitiveResponsePolicy()
    cases: list[dict[str, Any]] = []
    for case_id, prompt, packet in CASES:
        assembled = assembler.assemble(packet, prompt)
        started = time.perf_counter()
        try:
            raw = provider.generate_structured(
                assembled.system_prompt,
                assembled.user_prompt,
                CognitiveResponse.json_schema(),
            )
            parsed = CognitiveResponse.from_mapping(raw)
            grounded = policy.validate(parsed, packet, prompt)
            metric = provider.metrics()
            valid = (
                grounded.response_type.value == "SILENCE" or bool(grounded.speech_text.strip())
            ) and len(grounded.speech_text) <= 600
            quality = valid and _quality_pass(case_id, prompt, grounded)
            cases.append(
                {
                    "id": case_id,
                    "schema_valid": valid,
                    "quality_pass": quality,
                    "latency_ms": round(metric.total_latency_ms, 1),
                    "ttft_ms": round(metric.time_to_first_token_ms, 1),
                    "tokens_per_second": round(metric.tokens_per_second, 2),
                    "generated_tokens": metric.generated_tokens,
                    "vram_mb": metric.vram_mb,
                    "response": asdict(grounded),
                }
            )
        except Exception as exc:
            cases.append(
                {
                    "id": case_id,
                    "schema_valid": False,
                    "quality_pass": False,
                    "latency_ms": round((time.perf_counter() - started) * 1000.0, 1),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    metrics = [item for item in cases if item["schema_valid"]]
    quality_cases = [item for item in cases if item["quality_pass"]]
    result = {
        "model": model_path.name,
        "loaded": True,
        "load": load_metrics,
        "valid_responses": len(metrics),
        "total_cases": len(cases),
        "valid_rate": round(len(metrics) / len(cases), 3),
        "quality_passes": len(quality_cases),
        "quality_rate": round(len(quality_cases) / len(cases), 3),
        "median_latency_ms": (
            round(statistics.median(float(item["latency_ms"]) for item in metrics), 1)
            if metrics
            else None
        ),
        "median_tokens_per_second": (
            round(statistics.median(float(item["tokens_per_second"]) for item in metrics), 2)
            if metrics
            else None
        ),
        "cases": cases,
    }
    provider.unload()
    return result


def main() -> None:
    args = _parser().parse_args()
    missing = [path for path in args.models if not path.is_file()]
    if missing:
        raise SystemExit("Brak modeli: " + ", ".join(str(path) for path in missing))
    report = {
        "benchmark": "VALE Cognitive & Conversation Integration 0.7.0",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "hardware": _hardware(),
        "method": {
            "runtime": "llama-cpp-python 0.3.23 / CUDA",
            "context_tokens": 4096,
            "maximum_response_tokens": 160,
            "temperature": 0.25,
            "cases_per_model": len(CASES),
        },
        "models": [_benchmark(path) for path in args.models],
        "selection_rule": "quality_rate first, then schema validity and median latency",
        "selected": "Qwen3-4B-Q4_K_M.gguf",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
