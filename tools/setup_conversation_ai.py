from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "conversation"
LLM_REPO = "Qwen/Qwen3-4B-GGUF"
LLM_FILE = "Qwen3-4B-Q4_K_M.gguf"
STT_REPO = "Systran/faster-whisper-small"
PIPER_REPO = "rhasspy/piper-voices"
PIPER_PREFIX = "pl/pl_PL/gosia/medium"
CANDIDATE_REPO = "Qwen/Qwen3-1.7B-GGUF"
CANDIDATE_FILE = "Qwen3-1.7B-Q8_0.gguf"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Download the local VALE conversation bundle")
    parser.add_argument(
        "--benchmark-candidate",
        action="store_true",
        help="also download the smaller comparison model used by the benchmark",
    )
    return parser


def _require_space(required_gb: float) -> None:
    free = shutil.disk_usage(ROOT).free / 1024**3
    if free < required_gb:
        raise RuntimeError(
            f"Za mało wolnego miejsca: {free:.1f} GB; potrzeba co najmniej {required_gb:.1f} GB"
        )
    print(f"Wolne miejsce: {free:.1f} GB")


def _download_file(repo: str, filename: str, destination: Path) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    print(f"Pobieram {repo}/{filename}...")
    path = Path(hf_hub_download(repo, filename=filename, local_dir=destination))
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"Pobieranie nie utworzyło poprawnego pliku: {path}")
    print(f"  OK: {path.relative_to(ROOT)} ({path.stat().st_size / 1024**2:.1f} MB)")
    return path


def main() -> None:
    args = _parser().parse_args()
    _require_space(7.0 if args.benchmark_candidate else 5.0)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    llm = _download_file(LLM_REPO, LLM_FILE, MODEL_DIR)
    print(f"Pobieram {STT_REPO}...")
    stt = Path(snapshot_download(STT_REPO, local_dir=MODEL_DIR / "faster-whisper-small"))
    if not (stt / "model.bin").is_file():
        raise RuntimeError("Model STT jest niekompletny (brak model.bin)")
    print(f"  OK: {stt.relative_to(ROOT)}")

    piper_dir = MODEL_DIR / "piper"
    piper_model = _download_file(
        PIPER_REPO,
        f"{PIPER_PREFIX}/pl_PL-gosia-medium.onnx",
        piper_dir,
    )
    _download_file(
        PIPER_REPO,
        f"{PIPER_PREFIX}/pl_PL-gosia-medium.onnx.json",
        piper_dir,
    )
    _download_file(PIPER_REPO, f"{PIPER_PREFIX}/MODEL_CARD", piper_dir)

    candidate: Path | None = None
    if args.benchmark_candidate:
        candidate = _download_file(
            CANDIDATE_REPO,
            CANDIDATE_FILE,
            MODEL_DIR,
        )

    manifest = {
        "version": "0.7.0",
        "runtime": "local-only",
        "llm": {"repo": LLM_REPO, "file": str(llm.relative_to(ROOT))},
        "stt": {"repo": STT_REPO, "directory": str(stt.relative_to(ROOT))},
        "tts": {"repo": PIPER_REPO, "file": str(piper_model.relative_to(ROOT))},
        "benchmark_candidate": (
            None
            if candidate is None
            else {"repo": CANDIDATE_REPO, "file": str(candidate.relative_to(ROOT))}
        ),
    }
    (MODEL_DIR / "installed.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("\nPakiet rozmowy VALE 0.7.0 jest gotowy. Wszystkie modele działają lokalnie.")


if __name__ == "__main__":
    main()
