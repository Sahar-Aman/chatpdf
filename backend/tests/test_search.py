import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import DocumentStatus, User
from tests.fakes import FakeEmbedder
from tests.helpers import add_document, make_user


def search(client: TestClient, query: str, **extra):
    return client.post("/search", json={"query": query, **extra})


def test_search_returns_the_most_similar_chunk_first(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, user: User
):
    add_document(
        db,
        fake_embedder,
        user,
        "manual.txt",
        [
            "la fotosintesis convierte la luz solar en glucosa",
            "para restablecer la contrasena pulsa el enlace del correo",
            "la biblioteca abre de nueve a veintiuna horas",
        ],
    )

    response = search(client, "como restablecer mi contrasena")

    assert response.status_code == 200
    hits = response.json()
    assert hits[0]["text"] == "para restablecer la contrasena pulsa el enlace del correo"
    assert hits[0]["filename"] == "manual.txt"
    assert hits[0]["position"] == 1
    assert hits[0]["score"] > hits[1]["score"]


def test_search_respects_k(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, user: User
):
    add_document(db, fake_embedder, user, "a.txt", ["uno", "dos", "tres", "cuatro"])

    assert len(search(client, "uno", k=2).json()) == 2


def test_search_ignores_documents_that_are_not_done(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, user: User
):
    add_document(
        db, fake_embedder, user, "pendiente.txt", ["secreto"], status=DocumentStatus.PENDING
    )
    add_document(db, fake_embedder, user, "listo.txt", ["publico"])

    filenames = {hit["filename"] for hit in search(client, "secreto publico").json()}

    assert filenames == {"listo.txt"}


def test_search_never_returns_chunks_from_other_users(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder, user: User
):
    other = make_user(db, "otra@example.com")
    add_document(db, fake_embedder, other, "privado.txt", ["la clave del banco es 1234"])
    add_document(db, fake_embedder, user, "mio.txt", ["receta de paella"])

    hits = search(client, "la clave del banco es 1234", k=20).json()

    assert [hit["filename"] for hit in hits] == ["mio.txt"]


def test_search_requires_login(anon_client: TestClient):
    assert search(anon_client, "hola").status_code == 401


def test_search_with_no_documents_returns_empty_list(client: TestClient):
    response = search(client, "cualquier cosa")

    assert response.status_code == 200
    assert response.json() == []


def test_search_rejects_invalid_requests(client: TestClient):
    assert search(client, "").status_code == 422
    assert search(client, "hola", k=0).status_code == 422
    assert search(client, "hola", k=21).status_code == 422


def test_search_drops_chunks_below_the_minimum_score(
    client: TestClient,
    db: Session,
    fake_embedder: FakeEmbedder,
    user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    add_document(
        db,
        fake_embedder,
        user,
        "manual.txt",
        ["para restablecer la contrasena pulsa el enlace", "la fotosintesis produce glucosa"],
    )
    monkeypatch.setattr(settings, "min_score", 0.3)

    hits = search(client, "como restablecer mi contrasena").json()

    assert [h["text"] for h in hits] == ["para restablecer la contrasena pulsa el enlace"]
    assert all(h["score"] >= 0.3 for h in hits)


def test_search_returns_nothing_when_no_chunk_is_relevant_enough(
    client: TestClient,
    db: Session,
    fake_embedder: FakeEmbedder,
    user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    add_document(db, fake_embedder, user, "manual.txt", ["la fotosintesis produce glucosa"])
    monkeypatch.setattr(settings, "min_score", 0.3)

    assert search(client, "capital de australia").json() == []
