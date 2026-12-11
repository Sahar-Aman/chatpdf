import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol

import anthropic

from app.core.config import settings


class LLMNotConfigured(RuntimeError):
    """Falta la clave de API de Anthropic."""


class LLMRefused(RuntimeError):
    """El modelo se negó a responder (clasificadores de seguridad)."""


class LLMError(RuntimeError):
    """Fallo al hablar con la API (red, límite de uso, servidor...)."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass(frozen=True)
class AgentTurn:
    """Un turno del modelo en el bucle del agente."""

    text: str
    tool_calls: list[ToolCall]
    # Contenido completo tal como lo devolvió el modelo (incluidos los bloques de "thinking").
    # Hay que reenviarlo SIN tocar en el siguiente turno, o la API lo rechaza/descarta.
    raw_content: Any


@dataclass(frozen=True)
class LLMUsage:
    """Consumo de una llamada al modelo (los tokens de razonamiento cuentan como salida)."""

    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    latency_ms: int = 0


# El modelo avisa del consumo de cada llamada mediante esta función (si se le pasa una).
OnUsage = Callable[[LLMUsage], None]


class LLM(Protocol):
    """Genera texto a partir de un prompt de sistema y un mensaje de usuario.
    Permite sustituir a Claude por un falso en los tests."""

    def complete(self, system: str, user: str, on_usage: OnUsage | None = None) -> str: ...


class AgentLLM(Protocol):
    """Ejecuta un turno de conversación con herramientas."""

    def run_turn(
        self, system: str, messages: list, tools: list[dict], on_usage: OnUsage | None = None
    ) -> AgentTurn: ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str, max_tokens: int, effort: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens
        self._effort = effort

    def _create(self, on_usage: OnUsage | None, **kwargs) -> anthropic.types.Message:
        started = time.perf_counter()
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                output_config={"effort": self._effort},
                **kwargs,
            )
        except anthropic.APIError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc
        if on_usage is not None:
            usage = response.usage
            on_usage(
                LLMUsage(
                    model=response.model,
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cache_read_tokens=usage.cache_read_input_tokens or 0,
                    cache_write_tokens=usage.cache_creation_input_tokens or 0,
                    latency_ms=round((time.perf_counter() - started) * 1000),
                )
            )
        if response.stop_reason == "refusal":
            raise LLMRefused("El modelo rechazó la petición.")
        return response

    def complete(self, system: str, user: str, on_usage: OnUsage | None = None) -> str:
        response = self._create(
            on_usage, system=system, messages=[{"role": "user", "content": user}]
        )
        return "".join(block.text for block in response.content if block.type == "text")

    def run_turn(
        self, system: str, messages: list, tools: list[dict], on_usage: OnUsage | None = None
    ) -> AgentTurn:
        response = self._create(on_usage, system=system, messages=messages, tools=tools)
        if response.stop_reason == "max_tokens":
            raise LLMError("La respuesta del modelo se cortó (max_tokens).")
        return AgentTurn(
            text="".join(block.text for block in response.content if block.type == "text"),
            tool_calls=[
                ToolCall(id=block.id, name=block.name, input=block.input)
                for block in response.content
                if block.type == "tool_use"
            ],
            raw_content=response.content,
        )


@lru_cache
def get_llm() -> AnthropicLLM:
    if not settings.anthropic_api_key:
        raise LLMNotConfigured("Falta ANTHROPIC_API_KEY en la configuración del servidor.")
    return AnthropicLLM(
        settings.anthropic_api_key,
        settings.anthropic_model,
        settings.anthropic_max_tokens,
        settings.anthropic_effort,
    )
