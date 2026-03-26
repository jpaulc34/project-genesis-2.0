"""Pytest fixtures and configuration.

Uses existing database schema (from migrations). Does NOT drop/create tables
to avoid conflicts with shared DB. Bootstrap ensures Admin/Staff users exist.
Run `alembic upgrade head` before tests if schema is missing.
For full isolation, set DATABASE_URL_TEST to a dedicated test database.

Uses httpx.AsyncClient so the app runs in the same event loop as tests,
avoiding "Future attached to a different loop" with async DB.
"""

import asyncio
import os

import pytest
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# Set test env before app imports (PostgreSQL required)
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-16-chars")
os.environ.setdefault("ENV", "test")
os.environ.setdefault("RATE_LIMIT_LOGIN", "1000/minute")  # avoid 429 in tests
os.environ.setdefault("RATE_LIMIT_API", "10000/minute")   # avoid global API 429 in tests

from app.main import app
from app.api.deps import get_db
from app.core.config import settings
from app.core.security import hash_password
from app.core.permissions import ALL_PERMISSION_CODES
from app.models.permission import Permission, Role, RolePermission
from app.models.user import User
from app.db.session import AsyncSessionLocal

# AsyncClient runs the ASGI app in the same loop as the test
from httpx import ASGITransport


async def override_get_db():
    async with AsyncSessionLocal() as db:
        yield db


def _ensure_migrations():
    """Run Alembic migrations if permissions table is missing."""
    from app.db.init_db import init_db
    try:
        init_db()
    except Exception:
        pass  # May already be applied


async def _bootstrap_test_data():
    """Idempotent: ensure roles, permissions, admin and staff users exist."""
    _ensure_migrations()
    async with AsyncSessionLocal() as db:
        # Create permissions if missing
        for code in ALL_PERMISSION_CODES:
            r = await db.execute(select(Permission).where(Permission.code == code))
            if r.scalar_one_or_none() is None:
                db.add(Permission(code=code))
        await db.flush()

        # Create Admin and Staff roles if missing
        for name in ("Admin", "Staff"):
            r = await db.execute(select(Role).where(Role.name == name))
            if r.scalar_one_or_none() is None:
                role = Role(name=name)
                db.add(role)
                await db.flush()
                if name == "Admin":
                    perms = (await db.execute(select(Permission))).scalars().all()
                else:
                    r2 = await db.execute(
                        select(Permission).where(
                            Permission.code.in_(["pos_write", "order_read"])
                        )
                    )
                    perms = r2.scalars().all()
                for p in perms:
                    db.add(RolePermission(role_id=role.id, permission_id=p.id))
        await db.flush()

        # Create Admin user if missing
        admin_role = (await db.execute(select(Role).where(Role.name == "Admin"))).scalar_one_or_none()
        if admin_role:
            r = await db.execute(select(User).where(User.email == settings.ADMIN_EMAIL))
            if r.scalar_one_or_none() is None:
                admin = User(
                    name=settings.ADMIN_NAME,
                    email=settings.ADMIN_EMAIL,
                    role_id=admin_role.id,
                    password_hash=hash_password(settings.ADMIN_PASSWORD),
                )
                db.add(admin)
        await db.flush()

        # Create Staff user if missing
        staff_role = (await db.execute(select(Role).where(Role.name == "Staff"))).scalar_one_or_none()
        if staff_role:
            r = await db.execute(select(User).where(User.email == settings.STAFF_EMAIL))
            if r.scalar_one_or_none() is None:
                staff = User(
                    name=settings.STAFF_NAME,
                    email=settings.STAFF_EMAIL,
                    role_id=staff_role.id,
                    password_hash=hash_password(settings.STAFF_PASSWORD),
                )
                db.add(staff)

        await db.commit()


@pytest.fixture(scope="session")
async def _bootstrap():
    """Run bootstrap in the test event loop so DB pool is bound to it."""
    await _bootstrap_test_data()


@pytest.fixture
async def client(_bootstrap):
    """Async test client. App runs in same event loop as tests (fixes async DB loop)."""
    app.dependency_overrides[get_db] = override_get_db
    try:
        async with httpx.AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as c:
            yield c
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
async def admin_token(client: httpx.AsyncClient) -> str:
    """Get JWT token for admin user."""
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture
async def staff_token(client: httpx.AsyncClient) -> str:
    """Get JWT token for staff user."""
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.STAFF_EMAIL, "password": settings.STAFF_PASSWORD},
    )
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.fixture
def admin_headers(admin_token: str) -> dict:
    """Headers with admin auth for API requests."""
    return {"Authorization": f"Bearer {admin_token}"}


@pytest.fixture
def staff_headers(staff_token: str) -> dict:
    """Headers with staff auth for API requests."""
    return {"Authorization": f"Bearer {staff_token}"}


@pytest.fixture(scope="session")
async def db_session(_bootstrap) -> AsyncSession:
    """Async DB session for CRUD unit tests. Session-scoped to avoid RuntimeError on AsyncSession.close() teardown. Use _rollback_db_after_test in tests that modify data."""
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
async def _rollback_db_after_test(db_session: AsyncSession):
    """Roll back db_session after each test that uses it. Request this with db_session when needed."""
    yield
    try:
        await db_session.rollback()
    except RuntimeError:
        pass
