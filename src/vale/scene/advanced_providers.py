from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProviderDescriptor:
    name: str
    model: str
    license: str
    enabled_by_default: bool
    event_driven: bool
    purpose: str


class OptionalLocalProvider[T, R]:
    """Dependency-neutral adapter for event-driven models installed outside the base app."""

    def __init__(
        self,
        descriptor: ProviderDescriptor,
        loader: Callable[[], Callable[[T], R]] | None = None,
        unloader: Callable[[], None] | None = None,
    ) -> None:
        self.descriptor = descriptor
        self._loader = loader
        self._unloader = unloader
        self._callable: Callable[[T], R] | None = None

    @property
    def available(self) -> bool:
        return self._callable is not None

    def load(self) -> bool:
        if self._loader is None:
            return False
        self._callable = self._loader()
        return True

    def run(self, request: T) -> R:
        if self._callable is None:
            raise RuntimeError(f"Optional provider {self.descriptor.name} is not loaded")
        return self._callable(request)

    def unload(self) -> None:
        if self._unloader is not None:
            self._unloader()
        self._callable = None


GROUNDING_DINO = ProviderDescriptor(
    "grounding_dino",
    "IDEA-Research/grounding-dino-tiny",
    "Apache-2.0",
    False,
    True,
    "open-vocabulary object grounding",
)
SAM2 = ProviderDescriptor(
    "sam2", "sam2.1_hiera_tiny", "Apache-2.0", False, True, "prompted segmentation"
)
DEPTH_ANYTHING_V2_SMALL = ProviderDescriptor(
    "depth_anything_v2_small",
    "depth-anything/Depth-Anything-V2-Small-hf",
    "Apache-2.0 (Small only)",
    False,
    True,
    "relative monocular depth",
)
FLORENCE2_BASE_FT = ProviderDescriptor(
    "florence2", "microsoft/Florence-2-base-ft", "MIT", False, True, "scene semantics"
)
SMOLVLM2_500M = ProviderDescriptor(
    "smolvlm2",
    "HuggingFaceTB/SmolVLM2-500M-Video-Instruct",
    "Apache-2.0",
    False,
    True,
    "event-driven visual question answering",
)
