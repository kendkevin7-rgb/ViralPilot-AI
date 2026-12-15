"""Symmetric encryption for OAuth credentials at rest.

Production must supply a Fernet key through ``TOKEN_ENCRYPTION_KEY``. In
development and testing a deterministic key is derived from ``JWT_SECRET`` so
local data survives restarts without extra setup; the derived key must never be
used in production.
"""

import base64
import hashlib
import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class SecretDecryptError(Exception):
    """Raised when stored ciphertext cannot be decrypted with the current key."""


def _fernet() -> Fernet:
    settings = get_settings()
    configured = settings.token_encryption_key.strip()
    if configured:
        try:
            return Fernet(configured.encode("utf-8"))
        except (ValueError, TypeError) as exc:
            raise RuntimeError(
                "TOKEN_ENCRYPTION_KEY is not a valid Fernet key. Generate one with: "
                'python -c "from cryptography.fernet import Fernet; '
                'print(Fernet.generate_key().decode())"'
            ) from exc
    if settings.is_production:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is required in production")
    digest = hashlib.sha256(
        f"viralpilot-dev-token-encryption:{settings.jwt_secret}".encode()
    ).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise SecretDecryptError("Stored OAuth credential could not be decrypted.") from exc


def encrypt_json(payload: dict[str, Any]) -> str:
    return encrypt_secret(json.dumps(payload, separators=(",", ":")))


def decrypt_json(ciphertext: str) -> dict[str, Any]:
    try:
        value = json.loads(decrypt_secret(ciphertext))
    except json.JSONDecodeError as exc:
        raise SecretDecryptError("Stored OAuth credential is malformed.") from exc
    if not isinstance(value, dict):
        raise SecretDecryptError("Stored OAuth credential is malformed.")
    return value


__all__ = [
    "SecretDecryptError",
    "decrypt_json",
    "decrypt_secret",
    "encrypt_json",
    "encrypt_secret",
]
