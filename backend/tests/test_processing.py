import pytest
from sqlalchemy.orm import Session

from app.models import Document, DocumentStatus
from app.services.processing import process_document
from tests.fakes import FakeEmbedder


def make_document(db: Session, data: bytes, content_type: str = "text/plain") -> Document:
    document = Document(filename="doc.txt", content_type=content_type, data=data)
    db.add(document)
    db.commit()
    return document


@pytest.fixture
def fake_chunker(monkeypatch: pytest.MonkeyPatch):
    """Aísla el pipeline del troceado real (que se prueba aparte en test_chunking)."""
    monkeypatch.setattr(
        "app.services.processing.chunk_text", lambda text, *args, **kwargs: text.split()
    )


def test_process_document_stores_chunks_and_marks_done(
    db: Session, fake_chunker, fake_embedder: FakeEmbedder
):
    document = make_document(db, b"uno dos tres")

    process_document(db, document.id, fake_embedder)

    db.refresh(document)
    assert document.status == DocumentStatus.DONE
    assert [chunk.text for chunk in document.chunks] == ["uno", "dos", "tres"]
    assert [chunk.position for chunk in document.chunks] == [0, 1, 2]


def test_process_document_stores_an_embedding_per_chunk(
    db: Session, fake_chunker, fake_embedder: FakeEmbedder
):
    document = make_document(db, b"uno dos")

    process_document(db, document.id, fake_embedder)

    db.refresh(document)
    assert all(
        chunk.embedding is not None and len(chunk.embedding) == 384 for chunk in document.chunks
    )


def test_process_document_is_idempotent(db: Session, fake_chunker, fake_embedder: FakeEmbedder):
    document = make_document(db, b"uno dos")

    process_document(db, document.id, fake_embedder)
    process_document(db, document.id, fake_embedder)

    db.refresh(document)
    assert len(document.chunks) == 2


def test_process_document_marks_failed_on_unsupported_type(
    db: Session, fake_chunker, fake_embedder: FakeEmbedder
):
    document = make_document(db, b"\x89PNG", content_type="image/png")

    process_document(db, document.id, fake_embedder)

    db.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert "image/png" in document.error
    assert document.chunks == []


def test_process_document_marks_failed_when_embedding_fails(db: Session, fake_chunker):
    class BrokenEmbedder:
        def embed_documents(self, texts):
            raise RuntimeError("modelo no disponible")

        def embed_query(self, text):
            raise RuntimeError("modelo no disponible")

    document = make_document(db, b"uno dos")

    process_document(db, document.id, BrokenEmbedder())

    db.refresh(document)
    assert document.status == DocumentStatus.FAILED
    assert "modelo no disponible" in document.error


def test_process_document_ignores_unknown_id(db: Session, fake_embedder: FakeEmbedder):
    process_document(db, 123456, fake_embedder)  # no debe lanzar
