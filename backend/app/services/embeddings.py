from functools import lru_cache
from typing import Protocol

# Modelo multilingüe (incluye español) que se ejecuta dentro del propio backend:
# no necesita cuenta ni clave de API. Genera vectores de 384 dimensiones.
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIM = 384


class Embedder(Protocol):
    """Convierte texto en vectores. Permite cambiar de proveedor (p. ej. Voyage AI)
    sin tocar el resto de la aplicación."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    def __init__(self) -> None:
        self._model = None

    def _load(self):
        # Carga perezosa: importar fastembed y cargar el modelo es lento y solo
        # hace falta cuando realmente se va a embeber algo.
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(MODEL_NAME)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        return [vector.tolist() for vector in self._load().embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache
def get_embedder() -> Embedder:
    return FastEmbedEmbedder()
