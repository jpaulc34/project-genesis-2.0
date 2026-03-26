"""Unit tests for app.crud.user."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud import user as crud
from app.models.user import User


@pytest.mark.asyncio(loop_scope="session")
async def test_get_by_email_not_found(db_session: AsyncSession, _rollback_db_after_test):
    result = await crud.get_by_email(db_session, "nonexistent@example.com")
    assert result is None


@pytest.mark.asyncio(loop_scope="session")
async def test_get_by_email_found(client, db_session: AsyncSession, _rollback_db_after_test):
    # Admin user is bootstrapped by client fixture
    from app.core.config import settings
    result = await crud.get_by_email(db_session, settings.ADMIN_EMAIL)
    assert result is not None
    assert result.email == settings.ADMIN_EMAIL
    assert result.role_id is not None


@pytest.mark.asyncio(loop_scope="session")
async def test_create_user(client, db_session: AsyncSession, _rollback_db_after_test):
    email = f"testuser-{uuid.uuid4().hex[:8]}@example.com"
    user = await crud.create(
        db_session,
        name="Test User",
        email=email,
        password="securepass123",
        role="Staff",
    )
    assert user.id is not None
    assert user.name == "Test User"
    assert user.email == email
    assert user.password_hash != "securepass123"


@pytest.mark.asyncio(loop_scope="session")
async def test_list_users(client, db_session: AsyncSession, _rollback_db_after_test):
    users, total = await crud.list_users(db_session)
    assert total >= 2  # Admin and Staff from bootstrap
    assert len(users) <= total
    assert all(isinstance(u, User) for u in users)


@pytest.mark.asyncio(loop_scope="session")
async def test_list_users_with_search(client, db_session: AsyncSession, _rollback_db_after_test):
    users, total = await crud.list_users(db_session, q="Admin")
    assert total >= 1
    assert any("admin" in u.email.lower() or "admin" in u.name.lower() for u in users)


@pytest.mark.asyncio(loop_scope="session")
async def test_update_user(client, db_session: AsyncSession, _rollback_db_after_test):
    user = await crud.get_by_email(db_session, "staff@example.com")
    assert user is not None
    updated = await crud.update(db_session, user, name="Updated Staff Name")
    assert updated.name == "Updated Staff Name"
