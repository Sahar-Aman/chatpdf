from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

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
    db: Session, query_embedding: list[float], *, owner_id: int, k: int = 5
) -> list[SearchHit]:
    """Devuelve los `k` trozos más parecidos a la consulta (distancia coseno en pgvector).

    Solo busca entre los documentos de `owner_id` (obligatorio, para no poder olvidar el filtro)
    que ya estén procesados y tengan embedding.
    """
    distance = Chunk.embedding.cosine_distance(query_embedding)
    rows = db.execute(
        select(Chunk, Document.filename, distance.label("distance"))
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Document.owner_id == owner_id,
            Document.status == DocumentStatus.DONE,
            Chunk.embedding.is_not(None),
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
