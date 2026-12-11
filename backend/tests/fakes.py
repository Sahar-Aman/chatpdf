import hashlib
import math
import re

from app.services.embeddings import EMBEDDING_DIM
from app.services.llm import LLMUsage


class FakeLLM:
    """Claude falso para tests: devuelve una respuesta fija y apunta qué se le envió."""

    def __init__(
        self, reply: str = "", error: Exception | None = None, usage: LLMUsage | None = None
    ) -> None:
        self.reply = reply
        self.error = error
        self.usage = usage
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str, on_usage=None) -> str:
        self.calls.append((system, user))
        if self.usage and on_usage:
            on_usage(self.usage)
        if self.error:
            raise self.error
        return self.reply


class FakeAgentLLM:
    """Modelo falso para el agente: devuelve turnos preparados de antemano y apunta lo recibido."""

    def __init__(
        self, turns: list, error: Exception | None = None, usage: LLMUsage | None = None
    ) -> None:
        self.turns = list(turns)
        self.error = error
        self.usage = usage
        self.calls: list[dict] = []

    def run_turn(self, system: str, messages: list, tools: list[dict], on_usage=None):
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        if self.usage and on_usage:
            on_usage(self.usage)
        if self.error:
            raise self.error
        return self.turns.pop(0)


class FakeEmbedder:
    """Embedder determinista para tests: bolsa de palabras con hash a EMBEDDING_DIM dimensiones.

    Dos textos que comparten palabras tienen vectores parecidos, lo justo para comprobar
    el ranking de la búsqueda sin descargar el modelo real.
    """

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * EMBEDDING_DIM
        for word in re.findall(r"\w+", text.lower()):
            index = int(hashlib.md5(word.encode()).hexdigest(), 16) % EMBEDDING_DIM
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)
