import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import cache

import bcrypt
import jwt

from app.core.config import get_settings
from app.core.errors import UnauthorizedError
from app.models.enums import UserType

# Design §11: bcrypt, cost 12.
BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(BCRYPT_ROUNDS)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


@cache
def _dummy_hash() -> str:
    return hash_password("timing-equaliser")


def burn_password_check() -> None:
    """Spend the same time as a real check, so unknown emails are not faster to reject."""
    verify_password("wrong", _dummy_hash())


# --------------------------------------------------------------------------- access tokens


@dataclass(frozen=True)
class Principal:
    """Who is calling, taken only from a verified token."""

    id: uuid.UUID
    role: UserType


def create_access_token(user_id: uuid.UUID, role: UserType) -> tuple[str, int]:
    """Return (jwt, lifetime_seconds). Claims per design §11: sub, role, exp."""
    settings = get_settings()
    now = datetime.now(UTC)
    lifetime = timedelta(minutes=settings.access_token_minutes)
    claims = {"sub": str(user_id), "role": role.value, "iat": now, "exp": now + lifetime}
    token = jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> Principal:
    settings = get_settings()
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "role", "exp"]},
        )
        return Principal(id=uuid.UUID(claims["sub"]), role=UserType(claims["role"]))
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token expired.", code="token_expired") from exc
    except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid token.", code="invalid_token") from exc


# --------------------------------------------------------------------------- refresh tokens


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    # The token is 384 random bits, so a fast hash is enough; bcrypt would add nothing.
    return hashlib.sha256(token.encode()).hexdigest()
