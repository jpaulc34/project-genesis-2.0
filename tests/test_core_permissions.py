"""Unit tests for app.core.permissions."""

import pytest
from types import SimpleNamespace

from app.core.permissions import (
    user_permission_codes,
    has_permission,
    can_read,
    can_write,
    PRODUCTS_WRITE,
    ORDER_READ,
    AUDIT_READ,
)


def _make_user(permission_codes: list[str]):
    """Create a mock user with given permission codes."""
    perms = [SimpleNamespace(permission=SimpleNamespace(code=c)) for c in permission_codes]
    role = SimpleNamespace(permissions=perms)
    return SimpleNamespace(role=role)


class TestUserPermissionCodes:
    def test_empty_permissions(self):
        user = _make_user([])
        assert user_permission_codes(user) == set()

    def test_single_permission(self):
        user = _make_user([PRODUCTS_WRITE])
        assert user_permission_codes(user) == {PRODUCTS_WRITE}

    def test_multiple_permissions(self):
        user = _make_user([PRODUCTS_WRITE, ORDER_READ, AUDIT_READ])
        assert user_permission_codes(user) == {PRODUCTS_WRITE, ORDER_READ, AUDIT_READ}


class TestHasPermission:
    def test_has_permission_true(self):
        user = _make_user([PRODUCTS_WRITE])
        assert has_permission(user, PRODUCTS_WRITE) is True

    def test_has_permission_false(self):
        user = _make_user([ORDER_READ])
        assert has_permission(user, PRODUCTS_WRITE) is False


class TestCanRead:
    def test_write_implies_read(self):
        """Having products_write allows reading products."""
        user = _make_user([PRODUCTS_WRITE])
        assert can_read(user, "products") is True

    def test_read_only_allows_read(self):
        user = _make_user([ORDER_READ])
        assert can_read(user, "order") is True

    def test_no_permission(self):
        user = _make_user([])
        assert can_read(user, "products") is False


class TestCanWrite:
    def test_has_write_permission(self):
        user = _make_user([PRODUCTS_WRITE])
        assert can_write(user, "products") is True

    def test_read_only_no_write(self):
        user = _make_user([ORDER_READ])
        assert can_write(user, "order") is False

    def test_no_permission(self):
        user = _make_user([])
        assert can_write(user, "products") is False
