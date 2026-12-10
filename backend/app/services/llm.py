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


class LLM(Protocol):
    """Genera texto a partir de un prompt de sistema y un mensaje de usuario.
    Permite sustituir a Claude por un falso en los tests."""

    def complete(self, system: str, user: str) -> str: ...


class AgentLLM(Protocol):
    """Ejecuta un turno de conversación con herramientas."""

    def run_turn(self, system: str, messages: list, tools: list[dict]) -> AgentTurn: ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str, max_tokens: int, effort: str) -> None:
        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model
        self._max_tokens = max_tokens
        self._effort = effort

    def _create(self, **kwargs) -> anthropic.types.Message:
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                output_config={"effort": self._effort},
                **kwargs,
            )
        except anthropic.APIError as exc:
            raise LLMError(f"{type(exc).__name__}: {exc}") from exc
        if response.stop_reason == "refusal":
            raise LLMRefused("El modelo rechazó la petición.")
        return response

    def complete(self, system: str, user: str) -> str:
        response = self._create(system=system, messages=[{"role": "user", "content": user}])
        return "".join(block.text for block in response.content if block.type == "text")

    def run_turn(self, system: str, messages: list, tools: list[dict]) -> AgentTurn:
        response = self._create(system=system, messages=messages, tools=tools)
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
