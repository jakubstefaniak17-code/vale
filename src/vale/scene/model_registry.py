from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True, slots=True)
class RegisteredModel:
    key: str
    title: str
    source: str
    revision: str
    target: Path
    weight: str
    sha256: str
    weights_license: str
    code_license: str
    commercial_note: str
    ignore_patterns: tuple[str, ...]

    @property
    def weight_path(self) -> Path:
        return self.target / self.weight

    def verify(self) -> tuple[bool, str]:
        if not self.weight_path.is_file():
            return False, "weight file missing"
        digest = hashlib.sha256()
        with self.weight_path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
                digest.update(chunk)
        actual = digest.hexdigest()
        return (actual == self.sha256, "ok" if actual == self.sha256 else f"SHA mismatch: {actual}")


def load_model_registry(
    path: Path = Path("config/local_ai_models.yaml"),
) -> dict[str, RegisteredModel]:
    with path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle)
    models: dict[str, RegisteredModel] = {}
    for key, value in raw["models"].items():
        models[key] = RegisteredModel(
            key,
            value["title"],
            value["source"],
            value["revision"],
            Path(value["target"]),
            value["weight"],
            value["sha256"],
            value["weights_license"],
            value["code_license"],
            value["commercial_note"],
            tuple(value.get("ignore_patterns", ())),
        )
    return models
