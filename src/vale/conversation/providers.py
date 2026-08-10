from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol

from vale.conversation.models import (
    LanguageModelMetrics,
    ProviderHealth,
)

TokenCallback = Callable[[str], None]


class LanguageModelProvider(Protocol):
    def load(self) -> ProviderHealth: ...

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        on_token: TokenCallback | None = None,
    ) -> str: ...

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: TokenCallback | None = None,
    ) -> dict[str, Any]: ...

    def cancel(self) -> None: ...

    def unload(self) -> None: ...

    def health(self) -> ProviderHealth: ...

    def metrics(self) -> LanguageModelMetrics: ...


class UnavailableLanguageModelProvider:
    def __init__(self, detail: str = "model file is missing") -> None:
        self.detail = detail
        self._metrics = LanguageModelMetrics(error=detail)

    def load(self) -> ProviderHealth:
        return self.health()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        on_token: TokenCallback | None = None,
    ) -> str:
        del system_prompt, user_prompt, on_token
        raise RuntimeError(self.detail)

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: TokenCallback | None = None,
    ) -> dict[str, Any]:
        del system_prompt, user_prompt, schema, on_token
        raise RuntimeError(self.detail)

    def cancel(self) -> None:
        return None

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(False, "missing", self.detail)

    def metrics(self) -> LanguageModelMetrics:
        return self._metrics


class ScriptedLanguageModelProvider:
    """Deterministic test provider; it is never selected by the production launcher."""

    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.cancelled = False

    def load(self) -> ProviderHealth:
        return self.health()

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        on_token: TokenCallback | None = None,
    ) -> str:
        del system_prompt, user_prompt
        text = str(self.response.get("speech_text", ""))
        if on_token is not None:
            on_token(text)
        return text

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        on_token: TokenCallback | None = None,
    ) -> dict[str, Any]:
        del system_prompt, user_prompt, schema
        if on_token is not None:
            on_token(str(self.response.get("speech_text", "")))
        return dict(self.response)

    def cancel(self) -> None:
        self.cancelled = True

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(True, "scripted-test", "deterministic test provider")

    def metrics(self) -> LanguageModelMetrics:
        return LanguageModelMetrics(model="scripted-test", device="test")
