import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.services.llm import LLMNotConfigured, LLMRefused, get_llm
from tests.fakes import FakeEmbedder, FakeLLM
from tests.test_search import add_document


def ask(client: TestClient, question: str = "como restablecer mi contrasena", **extra):
    return client.post("/ask", json={"question": question, **extra})


@pytest.fixture
def llm() -> FakeLLM:
    fake = FakeLLM("Pulsa el enlace del correo [1].")
    app.dependency_overrides[get_llm] = lambda: fake
    return fake


def test_ask_answers_with_sources_from_the_documents(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, llm: FakeLLM
):
    add_document(
        db,
        fake_embedder,
        "manual.txt",
        ["para restablecer la contrasena pulsa el enlace del correo", "horario de la biblioteca"],
    )

    response = ask(client)

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Pulsa el enlace del correo [1]."
    assert len(body["sources"]) == 1
    source = body["sources"][0]
    assert source["n"] == 1
    assert source["filename"] == "manual.txt"
    assert source["text"] == "para restablecer la contrasena pulsa el enlace del correo"
    assert "contrasena" in llm.calls[0][1]


def test_ask_without_documents_says_so_and_does_not_call_the_model(
    client: TestClient, llm: FakeLLM
):
    response = ask(client)

    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert llm.calls == []


def test_ask_returns_503_when_the_api_key_is_missing(
    client: TestClient, db: Session, fake_embedder
):
    add_document(db, fake_embedder, "a.txt", ["contenido"])

    def not_configured():
        raise LLMNotConfigured("falta ANTHROPIC_API_KEY")

    app.dependency_overrides[get_llm] = not_configured

    response = ask(client, "contenido")

    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]


def test_ask_returns_502_when_the_model_refuses(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder
):
    add_document(db, fake_embedder, "a.txt", ["contenido"])
    app.dependency_overrides[get_llm] = lambda: FakeLLM(error=LLMRefused("rechazado"))

    assert ask(client, "contenido").status_code == 502


def test_ask_rejects_invalid_requests(client: TestClient, llm: FakeLLM):
    assert ask(client, "").status_code == 422
    assert ask(client, "hola", k=0).status_code == 422
