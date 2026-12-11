import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import LLMCall
from app.services.llm import LLMUsage
from app.services.pricing import estimate_cost

logger = logging.getLogger("app.llm")


@dataclass(frozen=True)
class UsageSummary:
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None  # None si alguna llamada era de un modelo sin precio conocido


class UsageRecorder:
    """Se le pasa al modelo como `on_usage`: guarda y registra cada llamada y suma el total."""

    def __init__(self, db: Session, user_id: int, endpoint: str) -> None:
        self._db = db
        self._user_id = user_id
        self._endpoint = endpoint
        self._calls: list[tuple[LLMUsage, float | None]] = []

    def __call__(self, usage: LLMUsage) -> None:
        cost = estimate_cost(usage)
        self._calls.append((usage, cost))
        self._db.add(
            LLMCall(
                user_id=self._user_id,
                endpoint=self._endpoint,
                model=usage.model,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cache_read_tokens=usage.cache_read_tokens,
                cache_write_tokens=usage.cache_write_tokens,
                cost_usd=cost,
                latency_ms=usage.latency_ms,
            )
        )
        self._db.commit()  # se guarda aunque la petición falle después
        logger.info(
            "llm_call",
            extra={
                "user_id": self._user_id,
                "endpoint": self._endpoint,
                "model": usage.model,
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cache_read_tokens": usage.cache_read_tokens,
                "cost_usd": cost,
                "latency_ms": usage.latency_ms,
            },
        )

    def summary(self) -> UsageSummary:
        costs = [cost for _, cost in self._calls]
        return UsageSummary(
            calls=len(self._calls),
            input_tokens=sum(u.input_tokens for u, _ in self._calls),
            output_tokens=sum(u.output_tokens for u, _ in self._calls),
            cost_usd=None if any(c is None for c in costs) else round(sum(costs), 6),
        )
