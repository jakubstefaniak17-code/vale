from __future__ import annotations

import argparse
import json
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from vale.common.config import load_config
from vale.conversation.local_llm import LlamaCppLanguageModelProvider
from vale.conversation.orchestrator import ConversationOrchestrator
from vale.memory.store import ConversationMemoryStore
from vale.scene.context import ConversationContextPacket


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure VALE conversation-first latency")
    parser.add_argument("prompt", nargs="?", default="Cześć, jak się dziś czujesz?")
    args = parser.parse_args()
    config = load_config("config/default.yaml").conversation
    provider = LlamaCppLanguageModelProvider(
        Path(config.model_path),
        config.context_tokens,
        config.gpu_layers,
        config.maximum_response_tokens,
        config.temperature,
    )
    health = provider.load()
    if not health.ready:
        raise SystemExit(health.detail)
    with tempfile.TemporaryDirectory(prefix="vale-fast-chat-") as directory:
        store = ConversationMemoryStore(Path(directory) / "memory.sqlite3")
        orchestrator = ConversationOrchestrator(provider, store, fast_text_mode=True)
        first_visible_at: float | None = None
        started = time.perf_counter()

        def on_token(token: str) -> None:
            nonlocal first_visible_at
            if token.strip() and first_visible_at is None:
                first_visible_at = time.perf_counter()

        response = orchestrator.process(
            args.prompt,
            ConversationContextPacket(0.0, False, (), (), (), None, False),
            on_token,
        )
        report = {
            "prompt": args.prompt,
            "response": response.speech_text,
            "visible_first_text_ms": (
                None if first_visible_at is None else (first_visible_at - started) * 1000.0
            ),
            "metrics": asdict(provider.metrics()),
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        store.close()
    provider.unload()


if __name__ == "__main__":
    main()
