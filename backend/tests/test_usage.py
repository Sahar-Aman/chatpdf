import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models import LLMCall, User, UserRole
from app.services.llm import AgentTurn, LLMUsage, get_llm
from tests.fakes import FakeAgentLLM, FakeEmbedder, FakeLLM
from tests.helpers import add_document, auth_headers, make_user

USAGE = LLMUsage(
    model="claude-opus-5-5", input_tokens=2_000, output_tokens=400, latency_ms=850
)  # = 0.016 USD


def final(text: str) -> AgentTurn:
    return AgentTurn(text=text, tool_calls=[], raw_content=[{"type": "text", "text": text}])


def test_ask_reports_tokens_and_cost_and_stores_the_call(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, user: User
):
    add_document(db, fake_embedder, user, "a.txt", ["la biblioteca abre a las nueve"])
    app.dependency_overrides[get_llm] = lambda: FakeLLM("Abre a las 9 [1].", usage=USAGE)

    body = client.post("/ask", json={"question": "biblioteca nueve"}).json()

    assert body["usage"] == {
        "calls": 1,
        "input_tokens": 2_000,
        "output_tokens": 400,
        "cost_usd": pytest.approx(0.016),
    }
    row = db.query(LLMCall).one()
    assert (row.user_id, row.endpoint, row.model) == (user.id, "ask", "claude-opus-5-5")
    assert (row.input_tokens, row.output_tokens, row.latency_ms) == (2_000, 400, 850)
    assert float(row.cost_usd) == pytest.approx(0.016)


def test_ask_without_documents_costs_nothing_and_stores_nothing(client: TestClient, db: Session):
    app.dependency_overrides[get_llm] = lambda: FakeLLM("no se llama", usage=USAGE)

    body = client.post("/ask", json={"question": "hola"}).json()

    assert body["usage"] == {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
    assert db.query(LLMCall).count() == 0


def test_agent_adds_up_the_usage_of_every_model_call(client: TestClient, db: Session):
    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([final("hola")], usage=USAGE)

    body = client.post("/agent", json={"message": "hola"}).json()

    assert body["usage"]["calls"] == 1
    assert db.query(LLMCall).one().endpoint == "agent"


def test_unknown_model_price_is_reported_as_null_not_zero(client: TestClient, db: Session):
    unknown = LLMUsage(model="modelo-nuevo", input_tokens=5, output_tokens=5)
    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([final("x")], usage=unknown)

    body = client.post("/agent", json={"message": "hola"}).json()

    assert body["usage"]["cost_usd"] is None
    assert db.query(LLMCall).one().cost_usd is None


def test_each_call_is_logged_with_tokens_and_cost(
    client: TestClient, caplog: pytest.LogCaptureFixture, user: User
):
    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([final("x")], usage=USAGE)

    with caplog.at_level(logging.INFO, logger="app.llm"):
        client.post("/agent", json={"message": "hola"})

    record = next(r for r in caplog.records if r.name == "app.llm")
    assert record.getMessage() == "llm_call"
    assert (record.endpoint, record.model, record.user_id) == ("agent", "claude-opus-5-5", user.id)
    assert (record.input_tokens, record.output_tokens) == (2_000, 400)
    assert record.cost_usd == pytest.approx(0.016)
    assert record.latency_ms == 850


def test_usage_endpoint_summarises_only_my_own_consumption(
    client: TestClient, db: Session, user: User
):
    other = make_user(db, "otra@example.com")
    for owner, tokens in ((user, 1_000), (user, 3_000), (other, 99_000)):
        db.add(
            LLMCall(
                user_id=owner.id,
                endpoint="ask",
                model="claude-opus-5-5",
                input_tokens=tokens,
                output_tokens=0,
                cost_usd=tokens * 4 / 1_000_000,
                latency_ms=1,
            )
        )
    db.commit()

    body = client.get("/usage").json()

    assert body["total"]["calls"] == 2
    assert body["total"]["input_tokens"] == 4_000
    assert body["total"]["cost_usd"] == pytest.approx(0.016)
    assert body["by_endpoint"] == [
        {
            "endpoint": "ask",
            "calls": 2,
            "input_tokens": 4_000,
            "output_tokens": 0,
            "cost_usd": pytest.approx(0.016),
        }
    ]


def test_usage_requires_login(anon_client: TestClient):
    assert anon_client.get("/usage").status_code == 401
    assert anon_client.get("/usage/all").status_code == 401


def test_usage_of_all_users_is_admin_only(client: TestClient, anon_client: TestClient, db: Session):
    assert client.get("/usage/all").status_code == 403

    admin = make_user(db, "admin@example.com", UserRole.ADMIN)
    db.add(
        LLMCall(
            user_id=admin.id,
            endpoint="ask",
            model="claude-opus-5-5",
            input_tokens=10,
            output_tokens=5,
            cost_usd=0.0001,
            latency_ms=1,
        )
    )
    db.commit()

    response = anon_client.get("/usage/all", headers=auth_headers(admin))

    assert response.status_code == 200
    assert [(row["email"], row["calls"]) for row in response.json()] == [("admin@example.com", 1)]
