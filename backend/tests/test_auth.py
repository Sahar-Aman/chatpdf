from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User, UserRole
from app.services.auth import create_access_token
from tests.helpers import DEFAULT_PASSWORD, auth_headers, make_user


def register(client: TestClient, email="nueva@example.com", password=DEFAULT_PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def login(client: TestClient, email="nueva@example.com", password=DEFAULT_PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_register_creates_a_regular_user_without_exposing_the_password(
    anon_client: TestClient, db: Session
):
    response = register(anon_client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "nueva@example.com"
    assert body["role"] == "user"
    assert "password" not in str(body).lower()
    stored = db.query(User).filter_by(email="nueva@example.com").one()
    assert stored.password_hash != DEFAULT_PASSWORD  # nunca en claro


def test_register_gives_admin_role_only_to_configured_admin_emails(
    anon_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "admin_emails", "jefa@example.com, otra@example.com")

    assert register(anon_client, "jefa@example.com").json()["role"] == "admin"
    assert register(anon_client, "cualquiera@example.com").json()["role"] == "user"


def test_register_rejects_duplicate_email_ignoring_case(anon_client: TestClient):
    register(anon_client, "Dup@Example.com")

    assert register(anon_client, "dup@example.com").status_code == 409


@pytest.mark.parametrize(
    ("email", "password"),
    [("no-es-un-email", DEFAULT_PASSWORD), ("a@example.com", "corta")],
)
def test_register_validates_input(anon_client: TestClient, email: str, password: str):
    assert register(anon_client, email, password).status_code == 422


def test_login_returns_a_token_that_identifies_the_user(anon_client: TestClient):
    register(anon_client)

    response = login(anon_client)

    assert response.status_code == 200
    token = response.json()["access_token"]
    me = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "nueva@example.com"


def test_login_fails_the_same_way_for_wrong_password_and_unknown_user(anon_client: TestClient):
    register(anon_client)

    wrong_password = login(anon_client, password="otra-contraseña-distinta")
    unknown_user = login(anon_client, email="nadie@example.com")

    assert wrong_password.status_code == unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json()  # no revela si el email existe


def test_me_requires_a_valid_token(anon_client: TestClient, user: User):
    assert anon_client.get("/auth/me").status_code == 401
    assert (
        anon_client.get("/auth/me", headers={"Authorization": "Bearer basura"}).status_code == 401
    )
    assert anon_client.get("/auth/me", headers=auth_headers(user)).status_code == 200


def test_token_signed_with_another_secret_is_rejected(anon_client: TestClient, user: User):
    forged = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(UTC) + timedelta(hours=1)},
        "otro-secreto-que-no-es-el-del-servidor",
        algorithm="HS256",
    )

    response = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {forged}"})

    assert response.status_code == 401


def test_expired_token_is_rejected(anon_client: TestClient, user: User):
    expired = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.jwt_secret,
        algorithm="HS256",
    )

    response = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"})

    assert response.status_code == 401


def test_unsigned_token_with_alg_none_is_rejected(anon_client: TestClient, user: User):
    unsigned = jwt.encode({"sub": str(user.id)}, key="", algorithm="none")

    response = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {unsigned}"})

    assert response.status_code == 401


def test_role_comes_from_the_database_not_from_the_token(
    anon_client: TestClient, db: Session, user: User
):
    """Aunque el token se emitió cuando era admin, si ya no lo es manda la base de datos."""
    user.role = UserRole.ADMIN
    db.commit()
    token = create_access_token(user)
    user.role = UserRole.USER
    db.commit()

    me = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert me.json()["role"] == "user"


def test_token_of_a_deleted_user_is_rejected(anon_client: TestClient, db: Session):
    ghost = make_user(db, "fantasma@example.com")
    headers = auth_headers(ghost)
    db.delete(ghost)
    db.commit()

    assert anon_client.get("/auth/me", headers=headers).status_code == 401
