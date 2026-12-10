from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.search import SearchHitOut, SearchRequest
from app.services.embeddings import Embedder, get_embedder
from app.services.retrieval import search_chunks

router = APIRouter(tags=["search"])


@router.post("/search", response_model=list[SearchHitOut])
def search(
    body: SearchRequest,
    db: Annotated[Session, Depends(get_db)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> list[dict]:
    hits = search_chunks(db, embedder.embed_query(body.query), body.k)
    return [asdict(hit) for hit in hits]
