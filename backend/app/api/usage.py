from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, require_admin
from app.db.session import get_db
from app.models import LLMCall, User

router = APIRouter(prefix="/usage", tags=["usage"])

DbSession = Annotated[Session, Depends(get_db)]

_TOTALS = (
    func.count(LLMCall.id).label("calls"),
    func.coalesce(func.sum(LLMCall.input_tokens), 0).label("input_tokens"),
    func.coalesce(func.sum(LLMCall.output_tokens), 0).label("output_tokens"),
    # Si alguna llamada no tiene precio conocido, el total tampoco es fiable: se devuelve nulo.
    func.sum(LLMCall.cost_usd).label("cost_usd"),
    func.count(LLMCall.id).filter(LLMCall.cost_usd.is_(None)).label("unpriced"),
)


def _totals(row) -> dict:
    cost = None if row.unpriced else float(row.cost_usd or 0)
    return {
        "calls": row.calls,
        "input_tokens": int(row.input_tokens),
        "output_tokens": int(row.output_tokens),
        "cost_usd": cost,
    }


@router.get("")
def my_usage(db: DbSession, user: CurrentUser) -> dict:
    """Consumo de tokens y coste del usuario que pregunta."""
    total = db.execute(select(*_TOTALS).where(LLMCall.user_id == user.id)).one()
    by_endpoint = db.execute(
        select(LLMCall.endpoint, *_TOTALS)
        .where(LLMCall.user_id == user.id)
        .group_by(LLMCall.endpoint)
        .order_by(LLMCall.endpoint)
    )
    return {
        "total": _totals(total),
        "by_endpoint": [{"endpoint": row.endpoint, **_totals(row)} for row in by_endpoint],
    }


@router.get("/all", dependencies=[Depends(require_admin)])
def all_usage(db: DbSession) -> list[dict]:
    """Consumo por usuario (solo administradores)."""
    rows = db.execute(
        select(User.email, *_TOTALS)
        .join(LLMCall, LLMCall.user_id == User.id)
        .group_by(User.email)
        .order_by(User.email)
    )
    return [{"email": row.email, **_totals(row)} for row in rows]
