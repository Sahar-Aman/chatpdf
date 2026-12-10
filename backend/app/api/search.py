from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.schemas.search import AskRequest, AskResponse, SearchHitOut, SearchRequest
from app.services.answering import answer_question
from app.services.embeddings import Embedder, get_embedder
from app.services.llm import LLM, LLMError, LLMRefused, get_llm
from app.services.retrieval import search_chunks

router = APIRouter(tags=["search"])


@router.post("/search", response_model=list[SearchHitOut])
def search(
    body: SearchRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
) -> list[dict]:
    hits = search_chunks(db, embedder.embed_query(body.query), owner_id=user.id, k=body.k)
    return [asdict(hit) for hit in hits]


@router.post("/ask", response_model=AskResponse)
def ask(
    body: AskRequest,
    user: CurrentUser,  # primero: un anónimo recibe 401 antes de cualquier otra comprobación
    db: Annotated[Session, Depends(get_db)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    llm: Annotated[LLM, Depends(get_llm)],
) -> dict:
    hits = search_chunks(db, embedder.embed_query(body.question), owner_id=user.id, k=body.k)
    try:
        answer = answer_question(body.question, hits, llm)
    except LLMRefused as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail="Error al consultar el modelo.") from exc
    return {"answer": answer.answer, "sources": [asdict(source) for source in answer.sources]}
