import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from testcontainers.community.postgres import PostgresContainer

from app.core.config import settings
from app.db.session import get_db
from app.main import app
from app.models import User
from app.services.embeddings import get_embedder
from tests.fakes import FakeEmbedder
from tests.helpers import auth_headers, make_user

# El contenedor "reaper" da problemas en Windows; el `with` ya limpia el contenedor.
os.environ.setdefault("TESTCONTAINERS_RYUK_DISABLED", "true")

BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Postgres real (con pgvector) para toda la sesión de tests, migrado con Alembic."""
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as postgres:
        url = postgres.get_connection_url()
        alembic_cfg = Config(str(BACKEND_DIR / "alembic.ini"))
        alembic_cfg.set_main_option("sqlalchemy.url", url)
        command.upgrade(alembic_cfg, "head")

        engine = create_engine(url)
        yield engine
        engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """Sesión aislada: todo lo que haga el test se deshace al terminar."""
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def enqueued(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Sustituye la cola de Celery y apunta qué documentos se encolan."""
    calls: list[int] = []
    monkeypatch.setattr(
        "app.api.documents.process_document_task.delay",
        lambda document_id: calls.append(document_id),
    )
    return calls


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture(autouse=True)
def jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "jwt_secret", "secreto-solo-para-tests-0123456789abcdef")
    monkeypatch.setattr(settings, "admin_emails", "")
    # El embedder falso no tiene escala realista: el umbral se prueba aparte, explícitamente.
    monkeypatch.setattr(settings, "min_score", 0.0)


@pytest.fixture
def overrides(db: Session, enqueued: list[int], fake_embedder: FakeEmbedder) -> Iterator[None]:
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_embedder] = lambda: fake_embedder
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def user(db: Session) -> User:
    return make_user(db, "ana@example.com")


@pytest.fixture
def anon_client(overrides: None) -> TestClient:
    """Cliente sin sesión iniciada."""
    return TestClient(app)


@pytest.fixture
def client(overrides: None, user: User) -> TestClient:
    """Cliente con la sesión iniciada de `user` (rol normal)."""
    return TestClient(app, headers=auth_headers(user))
