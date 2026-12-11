import pytest

from app.services.llm import LLMUsage
from app.services.pricing import estimate_cost


def usage(model="claude-opus-5-5", **tokens) -> LLMUsage:
    return LLMUsage(model=model, **{"input_tokens": 0, "output_tokens": 0, **tokens})


def test_cost_uses_per_million_token_prices_for_input_and_output():
    # Opus 5.5: 4 USD / MTok de entrada y 20 USD / MTok de salida
    cost = estimate_cost(usage(input_tokens=1_000_000, output_tokens=100_000))

    assert cost == pytest.approx(4.0 + 2.0)


def test_cost_counts_cached_tokens_at_their_own_price():
    cost = estimate_cost(usage(cache_read_tokens=1_000_000, cache_write_tokens=1_000_000))

    assert cost == pytest.approx(0.20 + 5.0)


def test_cost_of_a_typical_rag_question_is_a_fraction_of_a_cent_or_a_few_cents():
    cost = estimate_cost(usage(input_tokens=2_000, output_tokens=400))

    assert cost == pytest.approx(0.008 + 0.008)


def test_unknown_model_has_no_estimate_instead_of_a_wrong_one():
    assert estimate_cost(usage(model="modelo-inventado", input_tokens=10)) is None
