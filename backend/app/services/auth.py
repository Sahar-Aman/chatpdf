from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.models import User

ALGORITHM = "HS256"

_hasher = PasswordHash.recommended()  # Argon2
# Hash de relleno: se verifica cuando el email no existe para que el login tarde lo mismo
# exista o no el usuario (evita enumerar emails por tiempo de respuesta).
_DUMMY_HASH = _hasher.hash("relleno-para-igualar-tiempos")


class InvalidToken(Exception):
    pass


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def create_access_token(user: User) -> str:
    if not settings.jwt_secret:
        raise RuntimeError("Falta JWT_SECRET en la configuración del servidor.")
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    # El token solo identifica al usuario. El rol NO va dentro: se lee de la base de datos
    # en cada petición, así un cambio de rol o un borrado de usuario surte efecto al instante.
    return jwt.encode({"sub": str(user.id), "exp": expires}, settings.jwt_secret, ALGORITHM)


def decode_access_token(token: str) -> int:
    """Devuelve el id del usuario. Lanza InvalidToken si el token no es válido."""
    try:
        # `algorithms` fijo: rechaza tokens "alg: none" y otros algoritmos.
        payload = jwt.decode(
            token, settings.jwt_secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise InvalidToken from exc
