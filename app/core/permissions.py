"""Permission codes and rule: write implies read. Write includes create, update, delete."""

# Scopes used in require_permission(scope, write=...)
DASHBOARD_WRITE = "dashboard_write"
POS_WRITE = "pos_write"
ORDER_READ = "order_read"
ORDER_WRITE = "order_write"
REPORTS_WRITE = "reports_write"
INVENTORY_WRITE = "inventory_write"
EMPLOYEES_WRITE = "employees_write"
USERS_WRITE = "users_write"
PRODUCTS_WRITE = "products_write"
AUDIT_READ = "audit_read"

ALL_PERMISSION_CODES = (
    DASHBOARD_WRITE,
    POS_WRITE,
    ORDER_READ,
    ORDER_WRITE,
    REPORTS_WRITE,
    INVENTORY_WRITE,
    EMPLOYEES_WRITE,
    USERS_WRITE,
    PRODUCTS_WRITE,
    AUDIT_READ,
)


def user_permission_codes(user) -> set[str]:
    """Set of permission codes for this user (from role)."""
    codes = set()
    for rp in user.role.permissions:
        codes.add(rp.permission.code)
    return codes


def has_permission(user, code: str) -> bool:
    """Check if user has this permission code."""
    return code in user_permission_codes(user)


def can_read(user, scope: str) -> bool:
    """Write implies read: can read if has scope_write or scope_read."""
    return has_permission(user, f"{scope}_write") or has_permission(user, f"{scope}_read")


def can_write(user, scope: str) -> bool:
    """Can write only if has scope_write."""
    return has_permission(user, f"{scope}_write")
