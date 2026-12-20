"""Security helpers: Argon2id passwords, JWT sessions, guest tracking tokens, HMAC media URLs."""

import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

# Argon2id password hasher (recommended over deprecated passlib on Python 3.12+/3.13)
_password_hash = PasswordHash.recommended()

# Crockford-inspired unambiguous alphabet for human-readable ticket codes
_CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def hash_password(plain_password: str) -> str:
    """Hash a password with Argon2id."""
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a password against an Argon2id hash in constant time."""
    if not password_hash:
        return False
    try:
        return _password_hash.verify(plain_password, password_hash)
    except Exception:
        return False


def create_access_token(
    subject: str,
    role: str,
    secret_key: str,
    algorithm: str = "HS256",
    expire_minutes: int = 30,
) -> str:
    """Issue a signed, short-lived JWT access token."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expire_minutes)).timestamp()),
        "jti": secrets.token_hex(8),
    }
    return jwt.encode(payload, secret_key, algorithm=algorithm)


def decode_access_token(token: str, secret_key: str, algorithm: str = "HS256") -> dict[str, Any]:
    """Decode and verify a JWT access token; raises jwt.PyJWTError on failure."""
    return jwt.decode(token, secret_key, algorithms=[algorithm])


def generate_ticket_code(year: int | None = None) -> str:
    """Generate a readable ticket reference such as CS-2026-7K4M9P."""
    yr = year or datetime.now(UTC).year
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(6))
    return f"CS-{yr}-{suffix}"


def generate_tracking_token() -> tuple[str, str]:
    """Generate a secret guest tracking token and its SHA-256 hash.

    Only the hash is stored in PostgreSQL; the plaintext token is returned ONCE
    at ticket creation so citizens can view/reopen their own ticket securely
    without needing a full account.
    """
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_tracking_token(raw_token)


def hash_tracking_token(raw_token: str) -> str:
    """Compute SHA-256 hex digest of a tracking token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_tracking_token(raw_token: str | None, stored_hash: str) -> bool:
    """Constant-time verification of a guest tracking token."""
    if not raw_token or not stored_hash:
        return False
    candidate = hash_tracking_token(raw_token)
    return hmac.compare_digest(candidate, stored_hash)


def sign_media_url_params(media_id: str, secret: str, expire_seconds: int = 300) -> tuple[int, str]:
    """Create an expiring HMAC-SHA256 signature for private media access."""
    exp = int(time.time()) + expire_seconds
    message = f"{media_id}:{exp}".encode()
    sig = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return exp, sig


def verify_media_signature(media_id: str, exp: int, sig: str, secret: str) -> bool:
    """Verify expiration and HMAC-SHA256 signature in constant time."""
    if not sig or exp < int(time.time()):
        return False
    message = f"{media_id}:{exp}".encode()
    expected = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
