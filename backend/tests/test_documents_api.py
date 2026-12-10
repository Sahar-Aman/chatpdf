import pytest
from fastapi.testclient import TestClient

from app.core.config import settings


def upload(client: TestClient, content: bytes = b"hola mundo", content_type: str = "text/plain"):
    return client.post("/documents", files={"file": ("nota.txt", content, content_type)})


def test_upload_creates_pending_document_and_enqueues_task(client: TestClient, enqueued: list[int]):
    response = upload(client)

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "nota.txt"
    assert body["status"] == "pending"
    assert body["chunk_count"] == 0
    assert enqueued == [body["id"]]


def test_upload_rejects_unsupported_type(client: TestClient, enqueued: list[int]):
    response = upload(client, content_type="image/png")

    assert response.status_code == 415
    assert enqueued == []


def test_upload_rejects_empty_file(client: TestClient, enqueued: list[int]):
    response = upload(client, content=b"")

    assert response.status_code == 400
    assert enqueued == []


def test_upload_rejects_file_over_size_limit(
    client: TestClient, enqueued: list[int], monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "max_upload_bytes", 5)

    response = upload(client, content=b"123456")

    assert response.status_code == 413
    assert enqueued == []


def test_upload_returns_503_and_marks_failed_when_queue_is_down(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    def broken_delay(document_id: int):
        raise ConnectionError("redis down")

    monkeypatch.setattr("app.api.documents.process_document_task.delay", broken_delay)

    response = upload(client)
    assert response.status_code == 503

    documents = client.get("/documents").json()
    assert documents[0]["status"] == "failed"


def test_list_returns_newest_first(client: TestClient):
    first = upload(client).json()["id"]
    second = upload(client).json()["id"]

    ids = [doc["id"] for doc in client.get("/documents").json()]

    assert ids[:2] == [second, first]


def test_get_document_and_404(client: TestClient):
    document_id = upload(client).json()["id"]

    assert client.get(f"/documents/{document_id}").status_code == 200
    assert client.get("/documents/999999").status_code == 404
