from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

from vale.common.config import load_config
from vale.conversation.local_llm import (
    LlamaCppLanguageModelProvider,
    prepare_runtime_library_path,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verify the VALE 0.7 conversation bundle")
    parser.add_argument("--load-model", action="store_true")
    return parser


def main() -> None:
    args = _parser().parse_args()
    config = load_config("config/default.yaml").conversation
    required_modules = ("llama_cpp", "faster_whisper", "piper", "sounddevice")
    missing_modules = [name for name in required_modules if importlib.util.find_spec(name) is None]
    required_paths = (
        Path(config.model_path),
        Path(config.stt_model_path) / "model.bin",
        Path(config.tts_model_path),
        Path(config.tts_model_path + ".json"),
    )
    missing_paths = [str(path) for path in required_paths if not path.is_file()]
    if missing_modules or missing_paths:
        if missing_modules:
            print("BRAK MODUŁÓW:", ", ".join(missing_modules))
        if missing_paths:
            print("BRAK PLIKÓW:")
            for path in missing_paths:
                print(f"  - {path}")
        raise SystemExit(1)

    print("LLM/STT/TTS: PLIKI I ZALEŻNOŚCI OK")
    prepare_runtime_library_path()
    from llama_cpp import llama_cpp

    print(
        f"GPU OFFLOAD: {'YES' if llama_cpp.llama_supports_gpu_offload() else 'NO (CPU fallback)'}"
    )
    if args.load_model:
        provider = LlamaCppLanguageModelProvider(
            Path(config.model_path),
            config.context_tokens,
            config.gpu_layers,
            config.maximum_response_tokens,
        )
        health = provider.load()
        print(f"LLM LOAD: {'OK' if health.ready else 'BŁĄD'} — {health.detail}")
        metrics = provider.metrics()
        print(f"LOAD TIME: {metrics.load_time_ms:.0f} ms; RAM: {metrics.ram_mb} MB")
        provider.unload()
        if not health.ready:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
