from functools import lru_cache
from typing import Protocol

import anthropic

from app.core.config import settings


class LLMNotConfigured(RuntimeError):
    """Falta la clave de API de Anthropic."""


class LLMRefused(RuntimeError):
    """El modelo se negó a responder (clasificadores de seguridad)."""


class LLMError(RuntimeError):
    """Fallo al hablar con la API (red, límite de uso, servidor...)."""


class LLM(Protocol):
    """Genera texto a partir de un prompt de sistema y un mensaje de usuario.
    Permite sustituir a Claude por un falso en los tests."""

    def complete(self, system: str, user: str) -> str: ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str, max_tokens: int, effort: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens
        self._effort = effort

    def complete(self, system: str, user: str) -> str:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                output_config={"effort": self._effort},
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except anthropic.APIError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc
        if response.stop_reason == "refusal":
            raise LLMRefused("El modelo rechazó la petición.")
        return "".join(block.text for block in response.content if block.type == "text")


@lru_cache
def get_llm() -> LLM:
    if not settings.anthropic_api_key:
        raise LLMNotConfigured("Falta ANTHROPIC_API_KEY en la configuración del servidor.")
    return AnthropicLLM(
        settings.anthropic_api_key,
        settings.anthropic_model,
        settings.anthropic_max_tokens,
        settings.anthropic_effort,
    )
