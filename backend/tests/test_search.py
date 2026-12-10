from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus
from tests.fakes import FakeEmbedder


def add_document(
    db: Session,
    embedder: FakeEmbedder,
    filename: str,
    texts: list[str],
    status: DocumentStatus = DocumentStatus.DONE,
) -> Document:
    document = Document(filename=filename, content_type="text/plain", data=b"x", status=status)
    document.chunks = [
        Chunk(position=i, text=text, embedding=embedder.embed_query(text))
        for i, text in enumerate(texts)
    ]
    db.add(document)
    db.commit()
    return document


def search(client: TestClient, query: str, **extra):
    return client.post("/search", json={"query": query, **extra})


def test_search_returns_the_most_similar_chunk_first(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder
):
    add_document(
        db,
        fake_embedder,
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


def test_search_respects_k(client: TestClient, db: Session, fake_embedder: FakeEmbedder):
    add_document(db, fake_embedder, "a.txt", ["uno", "dos", "tres", "cuatro"])

    assert len(search(client, "uno", k=2).json()) == 2


def test_search_ignores_documents_that_are_not_done(
    client: TestClient, db: Session, fake_embedder: FakeEmbedder
):
    add_document(db, fake_embedder, "pendiente.txt", ["secreto"], status=DocumentStatus.PENDING)
    add_document(db, fake_embedder, "listo.txt", ["publico"])

    filenames = {hit["filename"] for hit in search(client, "secreto publico").json()}

    assert filenames == {"listo.txt"}


def test_search_with_no_documents_returns_empty_list(client: TestClient):
    response = search(client, "cualquier cosa")

    assert response.status_code == 200
    assert response.json() == []


def test_search_rejects_invalid_requests(client: TestClient):
    assert search(client, "").status_code == 422
    assert search(client, "hola", k=0).status_code == 422
    assert search(client, "hola", k=21).status_code == 422
