"""Unit tests for app.crud.role."""

import uuid
import pytest
from sqlalchemy import select

from app.crud import role as role_crud
from app.models.permission import Role, Permission
from app.models.user import User
from app.crud import user as user_crud


@pytest.mark.asyncio(loop_scope="session")
async def test_list_permissions(client, db_session, _rollback_db_after_test):
    perms = await role_crud.list_permissions(db_session)
    assert len(perms) >= 10  # ALL_PERMISSION_CODES
    assert all(hasattr(p, "code") for p in perms)


@pytest.mark.asyncio(loop_scope="session")
async def test_list_roles(client, db_session, _rollback_db_after_test):
    roles, total = await role_crud.list_roles(db_session)
    assert total >= 2  # Admin, Staff
    admin = next((r for r in roles if r.name == "Admin"), None)
    assert admin is not None
    assert len(admin.permissions) > 0


@pytest.mark.asyncio(loop_scope="session")
async def test_create_role(client, db_session, _rollback_db_after_test):
    name = f"TestRole-{uuid.uuid4().hex[:6]}"
    role = await role_crud.create_role(
        db_session, name, ["products_write", "order_read"]
    )
    assert role.id is not None
    assert role.name == name


@pytest.mark.asyncio(loop_scope="session")
async def test_update_role(client, db_session, _rollback_db_after_test):
    suffix = uuid.uuid4().hex[:6]
    role = await role_crud.create_role(db_session, f"UpdateTest-{suffix}", ["order_read"])
    updated = await role_crud.update_role(db_session, role, name=f"UpdatedRole-{suffix}")
    assert updated.name == f"UpdatedRole-{suffix}"


@pytest.mark.asyncio(loop_scope="session")
async def test_delete_role_with_users_raises(client, db_session, _rollback_db_after_test):
    # Staff role has users (staff@example.com)
    roles, _ = await role_crud.list_roles(db_session)
    staff_role = next((r for r in roles if r.name == "Staff"), None)
    assert staff_role is not None
    with pytest.raises(ValueError, match="Cannot delete role"):
        await role_crud.delete_role(db_session, staff_role)


@pytest.mark.asyncio(loop_scope="session")
async def test_delete_role_no_users(client, db_session, _rollback_db_after_test):
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.models.permission import Role
    name = f"DeletableRole-{uuid.uuid4().hex[:6]}"
    role = await role_crud.create_role(db_session, name, ["order_read"])
    role_id = role.id
    # Use a fresh session for delete + assert so we are not affected by db_session rollback
    async with AsyncSessionLocal() as db2:
        r = await role_crud.get_role(db2, role_id)
        assert r is not None
        await role_crud.delete_role(db2, r)
        # Direct SELECT to avoid session identity map; ensures the row is gone
        result = await db2.execute(select(Role).where(Role.id == role_id))
        assert result.scalar_one_or_none() is None
