import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

ALGORITHM = "HS256"
JTI_CLAIM = "jti"

# Bcrypt only uses the first 72 bytes of the password.
BCRYPT_MAX_PASSWORD_BYTES = 72
BCRYPT_ROUNDS = 12


def _normalize_password_for_bcrypt(password: str | None) -> bytes:
    """Normalize and truncate to 72 bytes (UTF-8). Returns bytes so bcrypt never sees > 72 bytes."""
    if password is None:
        password = ""
    return password.encode("utf-8")[:BCRYPT_MAX_PASSWORD_BYTES]


def hash_password(password: str | None) -> str:
    pw_bytes = _normalize_password_for_bcrypt(password)
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt(rounds=BCRYPT_ROUNDS)).decode("utf-8")


def verify_password(password: str | None, password_hash: str) -> bool:
    if not password_hash:
        return False
    pw_bytes = _normalize_password_for_bcrypt(password)
    ph_bytes = password_hash.encode("utf-8")

    # Support passlib bcrypt_sha256 format for backward compatibility
    if password_hash.startswith("$bcrypt-sha256$"):
        inner = password_hash.replace("$bcrypt-sha256$", "", 1)  # bcrypt hash already has leading $
        digest = hashlib.sha256(pw_bytes).digest()
        return bcrypt.checkpw(digest, inner.encode("utf-8"))

    return bcrypt.checkpw(pw_bytes, ph_bytes)

def create_access_token(subject: str, minutes: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = str(uuid.uuid4())
    to_encode = {"sub": subject, "exp": expire, JTI_CLAIM: jti}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(subject: str, days: int | None = None) -> str:
    """Create a long-lived refresh token (stored in Redis for one-time use + rotation)."""
    expire = datetime.now(timezone.utc) + timedelta(days=days or settings.REFRESH_TOKEN_EXPIRE_DAYS)
    jti = str(uuid.uuid4())
    to_encode = {"sub": subject, "exp": expire, JTI_CLAIM: jti, "type": "refresh"}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=ALGORITHM)


def token_ttl_seconds(payload: dict) -> int:
    """Return remaining TTL in seconds from token payload (exp claim)."""
    exp = payload.get("exp")
    if not exp:
        return settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    from time import time
    return max(0, int(exp - time()))


def refresh_token_ttl_seconds(payload: dict) -> int:
    """Remaining TTL for a refresh token payload."""
    exp = payload.get("exp")
    if not exp:
        return settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
    from time import time
    return max(0, int(exp - time()))
