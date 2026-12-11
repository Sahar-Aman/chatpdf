import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter


def make_record(**extra) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 1, "hola %s", ("mundo",), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_formatter_emits_one_json_object_with_message_and_extras():
    line = JsonFormatter().format(make_record(user_id=7, cost_usd=0.0123))

    data = json.loads(line)
    assert data["message"] == "hola mundo"
    assert data["level"] == "INFO"
    assert data["logger"] == "app.test"
    assert data["user_id"] == 7
    assert data["cost_usd"] == 0.0123
    assert "timestamp" in data


def test_json_formatter_includes_exception_info():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "fallo", (), sys.exc_info())

    assert "ValueError: boom" in json.loads(JsonFormatter().format(record))["exception"]


def test_every_response_carries_a_request_id(anon_client: TestClient):
    first = anon_client.get("/health")
    second = anon_client.get("/health")

    assert first.headers["x-request-id"]
    assert first.headers["x-request-id"] != second.headers["x-request-id"]


def test_requests_are_logged_with_method_path_status_and_duration(
    anon_client: TestClient, caplog: pytest.LogCaptureFixture
):
    with caplog.at_level(logging.INFO, logger="app.access"):
        response = anon_client.get("/health")

    record = next(r for r in caplog.records if r.name == "app.access")
    assert record.method == "GET"
    assert record.path == "/health"
    assert record.status_code == 200
    assert record.duration_ms >= 0
    assert record.request_id == response.headers["x-request-id"]


def test_authenticated_requests_log_the_user_id(
    client: TestClient, caplog: pytest.LogCaptureFixture, user
):
    with caplog.at_level(logging.INFO, logger="app.access"):
        client.get("/documents")

    record = next(r for r in caplog.records if r.name == "app.access")
    assert record.user_id == user.id


def test_secrets_never_appear_in_access_logs(
    anon_client: TestClient, caplog: pytest.LogCaptureFixture
):
    with caplog.at_level(logging.INFO, logger="app.access"):
        anon_client.post(
            "/auth/login?debug=1", json={"email": "a@example.com", "password": "contraseña-secreta"}
        )

    text = " ".join(str(vars(r)) for r in caplog.records)
    assert "contraseña-secreta" not in text
    assert "debug=1" not in text  # la query string tampoco se registra
