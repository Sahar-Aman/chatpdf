from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.config import settings
from app.db.session import get_db
from app.models import User, UserRole
from app.schemas.auth import Credentials, TokenOut, UserOut
from app.services.auth import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: Credentials, db: DbSession) -> User:
    email = body.email.strip().lower()
    role = UserRole.ADMIN if email in settings.admin_email_list else UserRole.USER
    user = User(email=email, password_hash=hash_password(body.password), role=role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Ya existe una cuenta con ese email") from exc
    return user


@router.post("/login", response_model=TokenOut)
def login(body: Credentials, db: DbSession) -> dict:
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    valid = verify_password(body.password, user.password_hash if user else None)
    if user is None or not valid:
        # Mismo mensaje para email desconocido y contraseña incorrecta.
        raise HTTPException(401, "Email o contraseña incorrectos")
    return {"access_token": create_access_token(user)}


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
