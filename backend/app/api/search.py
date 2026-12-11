from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.schemas.search import (
    AgentRequest,
    AgentResponse,
    AskRequest,
    AskResponse,
    SearchHitOut,
    SearchRequest,
)
from app.services.agent import run_agent
from app.services.agent_tools import ToolContext
from app.services.answering import answer_question
from app.services.embeddings import Embedder, get_embedder
from app.services.llm import LLM, AgentLLM, get_llm
from app.services.retrieval import search_chunks
from app.services.usage import UsageRecorder

router = APIRouter(tags=["search"])

# Los errores del modelo (LLMNotConfigured, LLMRefused, LLMError) se convierten en 503/502
# con manejadores globales registrados en app/main.py.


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
    usage = UsageRecorder(db, user.id, "ask")
    answer = answer_question(body.question, hits, llm, usage)
    return {
        "answer": answer.answer,
        "sources": [asdict(source) for source in answer.sources],
        "usage": asdict(usage.summary()),
    }


@router.post("/agent", response_model=AgentResponse)
def agent(
    body: AgentRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    embedder: Annotated[Embedder, Depends(get_embedder)],
    llm: Annotated[AgentLLM, Depends(get_llm)],
) -> dict:
    # El usuario sale de la sesión autenticada; el modelo nunca decide quién es.
    usage = UsageRecorder(db, user.id, "agent")
    result = run_agent(body.message, ToolContext(db=db, user=user, embedder=embedder), llm, usage)
    return {
        "answer": result.answer,
        "steps": [asdict(step) for step in result.steps],
        "usage": asdict(usage.summary()),
    }
