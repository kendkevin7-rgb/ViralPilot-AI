import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import bcrypt
import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings

settings = get_settings()

_TOKEN_TYPE_ACCESS = "access"


class TokenDecodeError(Exception):
    """Raised when a JWT cannot be validated."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        password.encode("utf-8"), bcrypt.gensalt(rounds=settings.bcrypt_rounds)
    ).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str) -> tuple[str, datetime]:
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": subject,
        "typ": _TOKEN_TYPE_ACCESS,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": secrets.token_hex(16),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )
    except InvalidTokenError as exc:
        raise TokenDecodeError(str(exc)) from exc
    if payload.get("typ") != _TOKEN_TYPE_ACCESS or not payload.get("sub"):
        raise TokenDecodeError("Invalid token type")
    return payload


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """Normalize datetimes read from SQLite (naive) to aware UTC datetimes."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def token_expiry(
    kind: Literal["refresh", "password_reset", "email_verification", "invitation"],
) -> datetime:
    now = utcnow()
    match kind:
        case "refresh":
            return now + timedelta(days=settings.refresh_token_expire_days)
        case "password_reset":
            return now + timedelta(minutes=settings.password_reset_token_expire_minutes)
        case "email_verification":
            return now + timedelta(hours=settings.email_verification_token_expire_hours)
        case "invitation":
            return now + timedelta(days=settings.invitation_expire_days)
