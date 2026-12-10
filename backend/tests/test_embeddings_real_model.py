"""Prueba con el modelo real de embeddings (descarga ~220 MB la primera vez).

No se ejecuta por defecto: `uv run pytest -m slow`.
"""

import math

import pytest

from app.services.embeddings import EMBEDDING_DIM, FastEmbedEmbedder

pytestmark = pytest.mark.slow


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def test_real_model_matches_meaning_across_different_words():
    embedder = FastEmbedEmbedder()
    query = embedder.embed_query("olvidé mi clave de acceso")
    related, unrelated = embedder.embed_documents(
        [
            "Para restablecer la contraseña pulsa en el enlace del correo.",
            "La fotosíntesis convierte la luz en glucosa.",
        ]
    )

    assert len(query) == EMBEDDING_DIM
    assert cosine(query, related) > cosine(query, unrelated) + 0.3
