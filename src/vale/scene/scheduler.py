from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ModelSpec:
    name: str
    estimated_vram_mb: int
    estimated_ram_mb: int
    priority: int
    event_driven: bool = False


@dataclass(frozen=True, slots=True)
class ModelStatus:
    name: str
    loaded: bool
    reason: str
    estimated_vram_mb: int


class LocalModelManager:
    """Budget gate and lifecycle owner; providers register lazy load/unload callbacks."""

    def __init__(self, vram_budget_mb: int = 3200, ram_budget_mb: int = 6000) -> None:
        self.vram_budget_mb = vram_budget_mb
        self.ram_budget_mb = ram_budget_mb
        self._specs: dict[str, ModelSpec] = {}
        self._loaders: dict[str, Callable[[], bool]] = {}
        self._unloaders: dict[str, Callable[[], None]] = {}
        self._loaded: set[str] = set()

    def register(
        self,
        spec: ModelSpec,
        loader: Callable[[], bool],
        unloader: Callable[[], None],
    ) -> None:
        self._specs[spec.name] = spec
        self._loaders[spec.name] = loader
        self._unloaders[spec.name] = unloader

    def load(self, name: str) -> ModelStatus:
        spec = self._specs[name]
        if name in self._loaded:
            return ModelStatus(name, True, "already loaded", spec.estimated_vram_mb)
        current_vram = sum(self._specs[item].estimated_vram_mb for item in self._loaded)
        current_ram = sum(self._specs[item].estimated_ram_mb for item in self._loaded)
        if current_vram + spec.estimated_vram_mb > self.vram_budget_mb:
            return ModelStatus(name, False, "VRAM budget exceeded", spec.estimated_vram_mb)
        if current_ram + spec.estimated_ram_mb > self.ram_budget_mb:
            return ModelStatus(name, False, "RAM budget exceeded", spec.estimated_vram_mb)
        loaded = self._loaders[name]()
        if loaded:
            self._loaded.add(name)
        return ModelStatus(
            name, loaded, "loaded" if loaded else "provider unavailable", spec.estimated_vram_mb
        )

    def unload(self, name: str) -> None:
        if name not in self._loaded:
            return
        self._unloaders[name]()
        self._loaded.remove(name)

    def unload_event_models(self) -> None:
        for name in tuple(self._loaded):
            if self._specs[name].event_driven:
                self.unload(name)

    def loaded(self) -> tuple[str, ...]:
        return tuple(sorted(self._loaded))


class InferenceScheduler:
    def __init__(self) -> None:
        self._last_run: dict[str, float] = {}

    def due(self, name: str, timestamp: float, frequency_hz: float, event: bool = False) -> bool:
        if frequency_hz <= 0.0 and not event:
            return False
        interval = 0.0 if event else 1.0 / frequency_hz
        last = self._last_run.get(name, float("-inf"))
        if timestamp - last < interval:
            return False
        self._last_run[name] = timestamp
        return True

    def clear(self) -> None:
        self._last_run.clear()
