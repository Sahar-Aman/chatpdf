from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Chunk, Document, DocumentStatus


@dataclass(frozen=True)
class SearchHit:
    chunk_id: int
    document_id: int
    filename: str
    position: int
    text: str
    score: float  # similitud coseno: 1 = idéntico, 0 = sin relación


def search_chunks(
    db: Session,
    query_embedding: list[float],
    *,
    owner_id: int,
    k: int = 5,
    min_score: float | None = None,
) -> list[SearchHit]:
    """Devuelve los `k` trozos más parecidos a la consulta (distancia coseno en pgvector).

    Descarta los que no llegan a `min_score` (por defecto `settings.min_score`): sin nada
    relevante devuelve una lista vacía en vez de los "menos malos".

    Solo busca entre los documentos de `owner_id` (obligatorio, para no poder olvidar el filtro)
    que ya estén procesados y tengan embedding.
    """
    threshold = settings.min_score if min_score is None else min_score
    distance = Chunk.embedding.cosine_distance(query_embedding)
    rows = db.execute(
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Document.owner_id == owner_id,
            Document.status == DocumentStatus.DONE,
            Chunk.embedding.is_not(None),
            distance <= 1.0 - threshold,
        )
        .order_by(distance)
        .limit(k)
    )
    return [
        SearchHit(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            filename=filename,
            position=chunk.position,
            text=chunk.text,
            score=1.0 - dist,
        )
        for chunk, filename, dist in rows
    ]
