from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from threading import Event
from typing import Any

from vale.conversation.models import LanguageModelMetrics, ProviderHealth
from vale.conversation.providers import TokenCallback


class OpenAICompatibleLanguageModelProvider:
    """Optional cloud provider behind the same boundary as local llama.cpp."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 45.0,
        maximum_response_tokens: int = 180,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.maximum_response_tokens = maximum_response_tokens
        self._cancel = Event()
        self._metrics = LanguageModelMetrics(model=self.model, device="cloud")

    def load(self) -> ProviderHealth:
        return self.health()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        on_token: TokenCallback | None = None,
    ) -> str:
        result = self._request(system_prompt, user_prompt, None)
        if on_token is not None:
            on_token(result)
        return result

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: TokenCallback | None = None,
    ) -> dict[str, Any]:
        result = self._request(system_prompt, user_prompt, schema)
        if on_token is not None:
            on_token(result)
        parsed = json.loads(result)
        if not isinstance(parsed, dict):
            raise ValueError("cloud structured response is not an object")
        return parsed

    def _request(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any] | None,
    ) -> str:
        if not self.api_key or not self.model:
            raise RuntimeError("cloud LLM is not configured")
        self._cancel.clear()
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": self.maximum_response_tokens,
            "temperature": 0.35,
        }
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "vale_response", "strict": True, "schema": schema},
            }
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                raw = json.loads(response.read().decode("utf-8"))
            if self._cancel.is_set():
                raise RuntimeError("generation cancelled")
            content = str(raw["choices"][0]["message"]["content"]).strip()
            usage = raw.get("usage", {})
            elapsed = (time.perf_counter() - started) * 1000.0
            self._metrics = LanguageModelMetrics(
                model=self.model,
                device="cloud",
                prompt_tokens=int(usage.get("prompt_tokens", 0)),
                generated_tokens=int(usage.get("completion_tokens", 0)),
                time_to_first_token_ms=elapsed,
                total_latency_ms=elapsed,
            )
            return content
        except (urllib.error.URLError, KeyError, ValueError, TypeError) as exc:
            elapsed = (time.perf_counter() - started) * 1000.0
            self._metrics = LanguageModelMetrics(
                model=self.model,
                device="cloud",
                total_latency_ms=elapsed,
                error=f"{type(exc).__name__}: {exc}",
            )
            raise RuntimeError(self._metrics.error) from exc

    def cancel(self) -> None:
        self._cancel.set()

    def unload(self) -> None:
        self._cancel.set()

    def health(self) -> ProviderHealth:
        ready = bool(self.api_key and self.model)
        return ProviderHealth(
            ready,
            self.model or "cloud-unconfigured",
            "cloud configured" if ready else "missing VALE_LLM_API_KEY or VALE_LLM_MODEL",
        )

    def metrics(self) -> LanguageModelMetrics:
        return self._metrics
