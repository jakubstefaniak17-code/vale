from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from vale.scene.model_registry import RegisteredModel, load_model_registry


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Install selected local AI model for VALE")
    parser.add_argument("model", nargs="?", choices=("depth", "grounding", "vlm", "all"))
    return parser


def _select() -> str:
    print("\nVALE Local AI V3.1 - wybierz model do instalacji:")
    print("  1 - Depth Anything V2 Small (zalecany, ok. 95 MB)")
    print("  2 - Grounding DINO Tiny (event-driven, ok. 660 MB)")
    print("  3 - SmolVLM2-500M (eksperymentalny, ok. 1.94 GB)")
    print("  4 - wszystkie po kolei")
    print("  0 - anuluj")
    return {"1": "depth", "2": "grounding", "3": "vlm", "4": "all"}.get(
        input("Wybor: ").strip(), "cancel"
    )


def _install(model: RegisteredModel) -> None:
    valid, _ = model.verify()
    if valid:
        print(f"[OK] {model.title} jest juz zainstalowany i ma poprawna sume SHA256.")
        return
    from huggingface_hub import snapshot_download

    print(f"\nPobieranie {model.title}")
    print(f"Zrodlo: {model.source}@{model.revision}")
    print(f"Wagi: {model.weights_license}; kod: {model.code_license}")
    print(f"Uwaga: {model.commercial_note}")
    with tempfile.TemporaryDirectory(prefix="vale-model-") as temporary:
        downloaded = Path(
            snapshot_download(
                model.source,
                revision=model.revision,
                local_dir=temporary,
                ignore_patterns=list(model.ignore_patterns),
            )
        )
        temporary_model = RegisteredModel(
            model.key,
            model.title,
            model.source,
            model.revision,
            downloaded,
            model.weight,
            model.sha256,
            model.weights_license,
            model.code_license,
            model.commercial_note,
            model.ignore_patterns,
        )
        valid, reason = temporary_model.verify()
        if not valid:
            raise RuntimeError(f"Pobrany model nie przeszedl kontroli: {reason}")
        model.target.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            downloaded,
            model.target,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".cache"),
        )
    valid, reason = model.verify()
    if not valid:
        raise RuntimeError(f"Model po instalacji nie przeszedl kontroli: {reason}")
    print(f"[OK] {model.title}: rewizja i SHA256 zweryfikowane.")


def main() -> None:
    selected = _parser().parse_args().model or _select()
    if selected == "cancel":
        print("Instalacja anulowana.")
        return
    registry = load_model_registry()
    keys = tuple(registry) if selected == "all" else (selected,)
    for key in keys:
        _install(registry[key])
    print("\nGotowe. Uruchom LOCAL_AI_VERIFY.bat, aby sprawdzic srodowisko.")


if __name__ == "__main__":
    main()
