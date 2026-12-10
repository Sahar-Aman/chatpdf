from sqlalchemy.orm import Session

from app.models import Chunk, Document, DocumentStatus, User, UserRole
from app.services.auth import create_access_token, hash_password
from tests.fakes import FakeEmbedder

DEFAULT_PASSWORD = "correct-horse-battery"


def make_user(
    db: Session,
    email: str = "ana@example.com",
    role: UserRole = UserRole.USER,
    password: str = DEFAULT_PASSWORD,
) -> User:
    user = User(email=email, password_hash=hash_password(password), role=role)
    db.add(user)
    db.commit()
    return user


def add_document(
    db: Session,
    embedder: FakeEmbedder,
    owner: User,
    filename: str,
    texts: list[str],
    status: DocumentStatus = DocumentStatus.DONE,
) -> Document:
    document = Document(
        owner_id=owner.id, filename=filename, content_type="text/plain", data=b"x", status=status
    )
    document.chunks = [
        Chunk(position=i, text=text, embedding=embedder.embed_query(text))
        for i, text in enumerate(texts)
    ]
    db.add(document)
    db.commit()
    return document


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user)}"}
