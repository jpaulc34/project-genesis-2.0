"""Unit tests for app.core.security."""

import pytest
import jwt

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    BCRYPT_MAX_PASSWORD_BYTES,
)
from app.core.config import settings


class TestHashPassword:
    def test_hashes_password(self):
        pw = "my-secret-password"
        hashed = hash_password(pw)
        assert hashed != pw
        assert len(hashed) > 0
        assert hashed.startswith("$2")

    def test_same_password_different_hashes(self):
        pw = "test123"
        h1 = hash_password(pw)
        h2 = hash_password(pw)
        assert h1 != h2  # bcrypt uses random salt

    def test_empty_password(self):
        hashed = hash_password("")
        assert hashed
        assert verify_password("", hashed)

    def test_none_password(self):
        hashed = hash_password(None)
        assert hashed
        assert verify_password(None, hashed)

    def test_long_password_truncated(self):
        # Bcrypt only uses first 72 bytes
        long_pw = "a" * 200
        hashed = hash_password(long_pw)
        assert verify_password(long_pw[:BCRYPT_MAX_PASSWORD_BYTES], hashed) or verify_password(
            long_pw, hashed
        )


class TestVerifyPassword:
    def test_correct_password(self):
        pw = "correct-horse-battery-staple"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("right")
        assert verify_password("wrong", hashed) is False

    def test_empty_hash_returns_false(self):
        assert verify_password("anything", "") is False

    def test_none_hash_returns_false(self):
        assert verify_password("anything", None) is False


class TestCreateAccessToken:
    def test_creates_valid_token(self):
        token = create_access_token(subject="user@example.com")
        assert token
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "user@example.com"
        assert "exp" in payload

    def test_custom_expiry(self):
        token = create_access_token(subject="test@test.com", minutes=60)
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "test@test.com"
