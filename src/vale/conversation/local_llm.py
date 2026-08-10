from __future__ import annotations

import gc
import json
import os
import time
from pathlib import Path
from threading import Event, RLock
from typing import Any

from vale.conversation.models import LanguageModelMetrics, ProviderHealth
from vale.conversation.providers import TokenCallback

_DLL_DIRECTORY_HANDLES: list[Any] = []


def prepare_runtime_library_path() -> None:
    """Expose CUDA DLLs bundled with PyTorch to llama.cpp on Windows."""
    if os.name != "nt" or _DLL_DIRECTORY_HANDLES:
        return
    try:
        import torch

        torch_lib = Path(torch.__file__).resolve().parent / "lib"
        if torch_lib.is_dir():
            _DLL_DIRECTORY_HANDLES.append(os.add_dll_directory(str(torch_lib)))
            os.environ["PATH"] = str(torch_lib) + os.pathsep + os.environ.get("PATH", "")
    except (ImportError, OSError):
        return


def _process_ram_mb() -> int:
    try:
        import psutil

        return int(round(float(psutil.Process().memory_info().rss) / 1024 / 1024))
    except ImportError:
        return 0


def _vram_mb() -> int:
    try:
        import torch

        if torch.cuda.is_available():
            free, total = torch.cuda.mem_get_info()
            return int(round((int(total) - int(free)) / 1024 / 1024))
    except ImportError:
        pass
    return 0


class LlamaCppLanguageModelProvider:
    """Local GGUF runtime with constrained JSON output and explicit lifecycle."""

    def __init__(
        self,
        model_path: Path,
        context_tokens: int = 4096,
        gpu_layers: int = -1,
        maximum_response_tokens: int = 320,
        temperature: float = 0.35,
        threads: int | None = None,
    ) -> None:
        self.model_path = model_path
        self.context_tokens = context_tokens
        self.gpu_layers = gpu_layers
        self.maximum_response_tokens = maximum_response_tokens
        self.temperature = temperature
        self.threads = threads
        self._model: Any = None
        self._lock = RLock()
        self._cancel = Event()
        self._metrics = LanguageModelMetrics(model=model_path.name, device="unloaded")

    def load(self) -> ProviderHealth:
        with self._lock:
            if self._model is not None:
                return self.health()
            if not self.model_path.is_file():
                self._metrics = LanguageModelMetrics(
                    model=self.model_path.name,
                    error=f"model missing: {self.model_path}",
                )
                return self.health()
            started = time.perf_counter()
            ram_before = _process_ram_mb()
            vram_before = _vram_mb()
            try:
                prepare_runtime_library_path()
                from llama_cpp import Llama

                kwargs: dict[str, Any] = {
                    "model_path": str(self.model_path),
                    "n_ctx": self.context_tokens,
                    "n_gpu_layers": self.gpu_layers,
                    "verbose": False,
                    "use_mmap": True,
                    "use_mlock": False,
                }
                if self.threads is not None:
                    kwargs["n_threads"] = self.threads
                self._model = Llama(**kwargs)
                self._metrics = LanguageModelMetrics(
                    model=self.model_path.name,
                    device="CUDA/llama.cpp" if self.gpu_layers != 0 else "CPU/llama.cpp",
                    load_time_ms=(time.perf_counter() - started) * 1000.0,
                    ram_mb=max(0, _process_ram_mb() - ram_before),
                    vram_mb=max(0, _vram_mb() - vram_before),
                )
            except Exception as exc:
                self._model = None
                self._metrics = LanguageModelMetrics(
                    model=self.model_path.name,
                    load_time_ms=(time.perf_counter() - started) * 1000.0,
                    error=f"{type(exc).__name__}: {exc}",
                )
            return self.health()

    def _ensure_loaded(self) -> Any:
        health = self.load()
        if not health.ready or self._model is None:
            raise RuntimeError(health.detail)
        return self._model

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        on_token: TokenCallback | None = None,
    ) -> str:
        result = self._complete(system_prompt, user_prompt, None, on_token)
        return str(result)

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: TokenCallback | None = None,
    ) -> dict[str, Any]:
        text = self._complete(system_prompt, user_prompt, schema, on_token)
        parsed = json.loads(str(text))
        if not isinstance(parsed, dict):
            raise ValueError("LLM structured response is not an object")
        return parsed

    def _complete(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any] | None,
        on_token: TokenCallback | None,
    ) -> str:
        with self._lock:
            model = self._ensure_loaded()
            self._cancel.clear()
            started = time.perf_counter()
            first_token_at: float | None = None
            chunks: list[str] = []
            kwargs: dict[str, Any] = {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt + "\n/no_think"},
                ],
                "temperature": self.temperature,
                "max_tokens": self.maximum_response_tokens,
                "stream": True,
            }
            if schema is not None:
                kwargs["response_format"] = {
                    "type": "json_object",
                    "schema": schema,
                }
            try:
                stream = model.create_chat_completion(**kwargs)
                for chunk in stream:
                    if self._cancel.is_set():
                        raise RuntimeError("generation cancelled")
                    choice = chunk.get("choices", [{}])[0]
                    delta = choice.get("delta", {})
                    token = str(delta.get("content") or "")
                    if not token:
                        continue
                    if first_token_at is None:
                        first_token_at = time.perf_counter()
                    chunks.append(token)
                    if on_token is not None:
                        on_token(token)
                elapsed = max(0.000001, time.perf_counter() - started)
                output = "".join(chunks).strip()
                prompt_tokens = len(model.tokenize((system_prompt + user_prompt).encode("utf-8")))
                generated_tokens = len(model.tokenize(output.encode("utf-8"))) if output else 0
                self._metrics = LanguageModelMetrics(
                    model=self.model_path.name,
                    device="CUDA/llama.cpp" if self.gpu_layers != 0 else "CPU/llama.cpp",
                    load_time_ms=self._metrics.load_time_ms,
                    prompt_tokens=prompt_tokens,
                    generated_tokens=generated_tokens,
                    time_to_first_token_ms=(
                        elapsed * 1000.0
                        if first_token_at is None
                        else (first_token_at - started) * 1000.0
                    ),
                    total_latency_ms=elapsed * 1000.0,
                    tokens_per_second=generated_tokens / elapsed,
                    ram_mb=_process_ram_mb(),
                    vram_mb=_vram_mb(),
                )
                return output
            except Exception as exc:
                self._metrics = LanguageModelMetrics(
                    model=self.model_path.name,
                    device=self._metrics.device,
                    load_time_ms=self._metrics.load_time_ms,
                    total_latency_ms=(time.perf_counter() - started) * 1000.0,
                    ram_mb=_process_ram_mb(),
                    vram_mb=_vram_mb(),
                    error=f"{type(exc).__name__}: {exc}",
                )
                raise

    def cancel(self) -> None:
        self._cancel.set()

    def unload(self) -> None:
        with self._lock:
            started = time.perf_counter()
            self._model = None
            gc.collect()
            try:
                import torch

                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except ImportError:
                pass
            self._metrics = LanguageModelMetrics(
                model=self.model_path.name,
                device="unloaded",
                unload_time_ms=(time.perf_counter() - started) * 1000.0,
            )

    def health(self) -> ProviderHealth:
        if self._model is not None:
            return ProviderHealth(True, self.model_path.name, self._metrics.device)
        if self._metrics.error:
            return ProviderHealth(False, self.model_path.name, self._metrics.error)
        if not self.model_path.is_file():
            return ProviderHealth(False, self.model_path.name, "model file is missing")
        return ProviderHealth(False, self.model_path.name, "not loaded")

    def metrics(self) -> LanguageModelMetrics:
        return self._metrics
