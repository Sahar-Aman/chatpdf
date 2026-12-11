from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models import User, UserRole
from app.services.llm import AgentTurn, LLMNotConfigured, LLMRefused, get_llm
from tests.fakes import FakeAgentLLM
from tests.helpers import auth_headers, make_user


def final(text: str) -> AgentTurn:
    return AgentTurn(text=text, tool_calls=[], raw_content=[{"type": "text", "text": text}])


def _returning(llm: FakeAgentLLM):
    """Dependencia de FastAPI que devuelve `llm` (una lambda con parámetros se tomaría como query)."""

    def dependency() -> FakeAgentLLM:
        return llm

    return dependency


def agent(client: TestClient, message: str = "hola"):
    return client.post("/agent", json={"message": message})


def test_agent_endpoint_returns_the_answer_and_the_tool_steps(client: TestClient):
    llm = FakeAgentLLM([final("Hola Ana")])
    app.dependency_overrides[get_llm] = lambda: llm

    response = agent(client)

    assert response.status_code == 200
    body = response.json()
    assert (body["answer"], body["steps"]) == ("Hola Ana", [])
    assert body["usage"]["calls"] == 0  # el modelo falso no informa de consumo


def test_agent_endpoint_requires_login(anon_client: TestClient):
    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([final("x")])

    assert agent(anon_client).status_code == 401


def test_agent_tools_depend_on_the_role_of_the_logged_in_user(
    db: Session, anon_client: TestClient, user: User
):
    admin = make_user(db, "admin@example.com", UserRole.ADMIN)
    seen: dict[str, set[str]] = {}

    for label, who in (("user", user), ("admin", admin)):
        llm = FakeAgentLLM([final("ok")])
        app.dependency_overrides[get_llm] = _returning(llm)
        anon_client.post("/agent", json={"message": "hola"}, headers=auth_headers(who))
        seen[label] = {tool["name"] for tool in llm.calls[0]["tools"]}

    assert "delete_document" not in seen["user"]
    assert "delete_document" in seen["admin"]


def test_agent_endpoint_maps_model_problems_to_http_errors(client: TestClient):
    def not_configured():
        raise LLMNotConfigured("falta ANTHROPIC_API_KEY")

    app.dependency_overrides[get_llm] = not_configured
    assert agent(client).status_code == 503

    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([], error=LLMRefused("no"))
    assert agent(client).status_code == 502


def test_agent_endpoint_validates_the_message(client: TestClient):
    app.dependency_overrides[get_llm] = lambda: FakeAgentLLM([final("x")])

    assert agent(client, "").status_code == 422
    assert agent(client, "a" * 4001).status_code == 422
