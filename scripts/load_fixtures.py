"""Load fixture data: permissions, role_permissions, admin + staff users, autoparts products/variants/inventory.
Run after migrations (roles already in DB from 003).

Usage: make load-fixtures  or  python -m scripts.load_fixtures
"""
import sys
from pathlib import Path

from sqlalchemy import inspect

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.init_db import init_db
from app.models.permission import Permission, Role, RolePermission
from app.models.user import User
from app.models.product import Product, Variant, ProductOptionType
from app.models.category import Category
from app.models.inventory import InventoryItem
from app.core.security import hash_password
from app.core.permissions import ALL_PERMISSION_CODES

ADMIN_EMAIL = settings.ADMIN_EMAIL
ADMIN_NAME = settings.ADMIN_NAME
ADMIN_PASSWORD = settings.ADMIN_PASSWORD
STAFF_EMAIL = settings.STAFF_EMAIL
STAFF_NAME = settings.STAFF_NAME
STAFF_PASSWORD = settings.STAFF_PASSWORD


def ensure_roles_and_permissions(db) -> None:
    """Idempotent: create permissions and roles; sync role_permissions. Run after migrations."""
    for code in ALL_PERMISSION_CODES:
        if db.query(Permission).filter(Permission.code == code).first() is None:
            db.add(Permission(code=code))
    db.flush()

    for name in ("Admin", "Staff"):
        role = db.query(Role).filter(Role.name == name).first()
        if role is None:
            role = Role(name=name)
            db.add(role)
            db.flush()
        # Sync role_permissions (roles may already exist from migration)
        existing_ids = {rp.permission_id for rp in role.permissions}
        if name == "Admin":
            perms = db.query(Permission).all()  # Admin gets all (including audit_read)
        else:
            perms = db.query(Permission).filter(Permission.code.in_(["pos_write", "order_read"])).all()
        for p in perms:
            if p.id not in existing_ids:
                db.add(RolePermission(role_id=role.id, permission_id=p.id))
    db.flush()


def ensure_admin_user(db) -> None:
    """Create or update the fixture admin user."""
    admin_role = db.query(Role).filter(Role.name == "Admin").first()
    if not admin_role:
        raise RuntimeError("Admin role not found. Run migrations first (alembic upgrade head).")

    user = db.query(User).filter(User.email == ADMIN_EMAIL).first()
    if user:
        user.name = ADMIN_NAME
        user.role_id = admin_role.id
        user.password_hash = hash_password(ADMIN_PASSWORD)
        print(f"Updated existing user: {ADMIN_EMAIL}")
    else:

        if not ADMIN_PASSWORD:
            raise RuntimeError("ADMIN_PASSWORD is not set")

        user = User(
            name=ADMIN_NAME,
            email=ADMIN_EMAIL,
            role_id=admin_role.id,
            password_hash=hash_password(ADMIN_PASSWORD),
        )
        db.add(user)
        print(f"Created admin user: {ADMIN_EMAIL}")
    db.commit()


def ensure_staff_user(db) -> None:
    """Create or update the fixture staff user (for testing Staff vs Admin access)."""
    staff_role = db.query(Role).filter(Role.name == "Staff").first()
    if not staff_role:
        raise RuntimeError("Staff role not found. Run migrations first (alembic upgrade head).")

    user = db.query(User).filter(User.email == STAFF_EMAIL).first()
    if user:
        user.name = STAFF_NAME
        user.role_id = staff_role.id
        user.password_hash = hash_password(STAFF_PASSWORD)
        print(f"Updated existing user: {STAFF_EMAIL}")
    else:
        if not STAFF_PASSWORD:
            raise RuntimeError("STAFF_PASSWORD is not set")
        user = User(
            name=STAFF_NAME,
            email=STAFF_EMAIL,
            role_id=staff_role.id,
            password_hash=hash_password(STAFF_PASSWORD),
        )
        db.add(user)
        print(f"Created staff user: {STAFF_EMAIL}")
    db.commit()


# Autoparts fixture data for products and variants using flexible options.
# Each product defines its option_types; each variant defines concrete options.
AUTOPARTS_FIXTURES = [
    {
        "product_code": "BAT-12V-060",
        "sku": "BAT-12V-060",
        "name": "Car Battery 12V",
        "description": "12V automotive battery",
        "cost": 2500.0,
        "categories": ["Batteries"],
        "option_types": ["capacity", "brand", "terminal_type"],
        "variants": [
            {
                "variant_code": "BAT-45AH-MOT-STD",
                "sku": "BAT-45AH-MOT-STD",
                "name": "Car Battery 45Ah Motolite Standard",
                "price": 3500.0,
                "cost": 2500.0,
                "stocks": 10,
                "low_stock_threshold": 3,
                "options": {"capacity": "45Ah", "brand": "Motolite", "terminal_type": "Standard"},
            },
            {
                "variant_code": "BAT-60AH-MOT-STD",
                "sku": "BAT-60AH-MOT-STD",
                "name": "Car Battery 60Ah Motolite Standard",
                "price": 4200.0,
                "cost": 3000.0,
                "stocks": 8,
                "low_stock_threshold": 3,
                "options": {"capacity": "60Ah", "brand": "Motolite", "terminal_type": "Standard"},
            },
            {
                "variant_code": "BAT-75AH-MOT-REV",
                "sku": "BAT-75AH-MOT-REV",
                "name": "Car Battery 75Ah Motolite Reversed",
                "price": 4800.0,
                "cost": 3400.0,
                "stocks": 5,
                "low_stock_threshold": 2,
                "options": {"capacity": "75Ah", "brand": "Motolite", "terminal_type": "Reversed"},
            },
        ],
    },
    {
        "product_code": "SUS-SHOCK-002",
        "sku": "SUS-SHOCK-002",
        "name": "Shock Absorber",
        "description": "Gas-charged shock absorber",
        "cost": 1500.0,
        "categories": ["Suspension"],
        "option_types": ["position", "vehicle_type"],
        "variants": [
            {
                "variant_code": "SUS-FL-SEDAN",
                "sku": "SUS-FL-SEDAN",
                "name": "Shock Absorber Front Left Sedan",
                "price": 2200.0,
                "cost": 1500.0,
                "stocks": 12,
                "low_stock_threshold": 4,
                "options": {"position": "Front Left", "vehicle_type": "Sedan"},
            },
            {
                "variant_code": "SUS-FR-SEDAN",
                "sku": "SUS-FR-SEDAN",
                "name": "Shock Absorber Front Right Sedan",
                "price": 2200.0,
                "cost": 1500.0,
                "stocks": 10,
                "low_stock_threshold": 4,
                "options": {"position": "Front Right", "vehicle_type": "Sedan"},
            },
        ],
    },
    {
        "product_code": "ELC-HL-011",
        "sku": "ELC-HL-011",
        "name": "Headlight Bulb H11",
        "description": "H11 headlight bulb",
        "cost": 300.0,
        "categories": ["Electrical"],
        "option_types": ["bulb_type", "color_temperature_k"],
        "variants": [
            {
                "variant_code": "H11-HAL-4300K",
                "sku": "H11-HAL-4300K",
                "name": "Headlight Bulb H11 Halogen 4300K",
                "price": 550.0,
                "cost": 300.0,
                "stocks": 20,
                "low_stock_threshold": 6,
                "options": {"bulb_type": "Halogen", "color_temperature_k": "4300"},
            },
            {
                "variant_code": "H11-LED-6000K",
                "sku": "H11-LED-6000K",
                "name": "Headlight Bulb H11 LED 6000K",
                "price": 850.0,
                "cost": 500.0,
                "stocks": 15,
                "low_stock_threshold": 5,
                "options": {"bulb_type": "LED", "color_temperature_k": "6000"},
            },
        ],
    },
    {
        "product_code": "BRK-PAD-FR-001",
        "sku": "BRK-PAD-FR-001",
        "name": "Brake Pad Set",
        "description": "Disc brake pad set",
        "cost": 1800.0,
        "categories": ["Brake System"],
        "option_types": ["position", "brand", "vehicle_fitment"],
        "variants": [
            {
                "variant_code": "BRK-FR-BREM-SED",
                "sku": "BRK-FR-BREM-SED",
                "name": "Brake Pad Set Front Brembo Sedan",
                "price": 2600.0,
                "cost": 1800.0,
                "stocks": 10,
                "low_stock_threshold": 4,
                "options": {"position": "Front", "brand": "Brembo", "vehicle_fitment": "Sedan"},
            },
            {
                "variant_code": "BRK-RR-AKEB-SUV",
                "sku": "BRK-RR-AKEB-SUV",
                "name": "Brake Pad Set Rear Akebono SUV",
                "price": 2500.0,
                "cost": 1700.0,
                "stocks": 8,
                "low_stock_threshold": 3,
                "options": {"position": "Rear", "brand": "Akebono", "vehicle_fitment": "SUV"},
            },
        ],
    },
    {
        "product_code": "OIL-5W30-004",
        "sku": "OIL-5W30-004",
        "name": "Engine Oil 5W-30",
        "description": "Synthetic engine oil",
        "cost": 500.0,
        "categories": ["Fluids"],
        "option_types": ["viscosity", "volume_l", "brand"],
        "variants": [
            {
                "variant_code": "OIL-5W30-1L-CASTROL",
                "sku": "OIL-5W30-1L-CASTROL",
                "name": "Engine Oil 5W-30 1L Castrol",
                "price": 850.0,
                "cost": 500.0,
                "stocks": 25,
                "low_stock_threshold": 8,
                "options": {"viscosity": "5W-30", "volume_l": "1", "brand": "Castrol"},
            },
            {
                "variant_code": "OIL-5W30-4L-CASTROL",
                "sku": "OIL-5W30-4L-CASTROL",
                "name": "Engine Oil 5W-30 4L Castrol",
                "price": 1850.0,
                "cost": 1200.0,
                "stocks": 15,
                "low_stock_threshold": 5,
                "options": {"viscosity": "5W-30", "volume_l": "4", "brand": "Castrol"},
            },
        ],
    },
]


def ensure_products_variants_inventory(db) -> None:
    """Idempotent: create autoparts products, variants, and one inventory row per variant. Skips if product_code already exists."""
    # Detect if product_option_types table exists (older DBs might not have migration 017 applied yet)
    conn = db.get_bind()
    inspector = inspect(conn)
    has_product_option_types = "product_option_types" in inspector.get_table_names()

    for item in AUTOPARTS_FIXTURES:
        existing = db.query(Product).filter(Product.product_code == item["product_code"]).first()
        if existing:
            continue

        variants_data = item.get("variants", [])
        default_threshold = item.get("low_stock_threshold", 5)

        if not variants_data:
            continue

        prices = [v["price"] for v in variants_data]
        price_min = min(prices)
        price_max = max(prices)

        product = Product(
            product_code=item["product_code"],
            sku=item["sku"],
            name=item["name"],
            description=item.get("description"),
            price_min=price_min,
            price_max=price_max,
            cost=item["cost"],
        )
        db.add(product)
        db.flush()

        # Attach categories (create if missing), using simple slug from name
        for cat_name in item.get("categories", []):
            slug = cat_name.lower().replace(" ", "-")
            category = db.query(Category).filter(Category.slug == slug).first()
            if category is None:
                category = Category(name=cat_name, slug=slug, description=None, parent_id=None, sort_order=0)
                db.add(category)
                db.flush()
            if category not in product.categories:
                product.categories.append(category)

        # Create product option types from configured keys (if table is available)
        if has_product_option_types:
            for opt_name in item.get("option_types", []):
                db.add(ProductOptionType(product_id=product.id, name=opt_name))
            db.flush()

        for v in variants_data:
            var = Variant(
                variant_code=v["variant_code"],
                sku=v["sku"],
                name=v["name"],
                size=v.get("size"),
                price=v["price"],
                cost=v.get("cost", item["cost"]),
                options=v.get("options", {}),
                product_id=product.id,
            )
            db.add(var)
            db.flush()
            stocks = v.get("stocks", 0)
            low_stock_threshold = v.get("low_stock_threshold", default_threshold)
            inv = InventoryItem(
                variant_id=var.id,
                description=f"Store stock: {var.name}",
                stocks=stocks,
                low_stock_threshold=low_stock_threshold,
            )
            db.add(inv)
        print(f"Created product: {product.product_code} ({product.name})")
    db.commit()


def main() -> None:
    # Ensure migrations are applied so required tables (permissions, products, variants, categories, etc.) exist.
    try:
        init_db()
    except Exception:
        # If migrations are already applied, init_db may raise; ignore to keep fixtures idempotent.
        pass

    db = SessionLocal()
    try:
        ensure_roles_and_permissions(db)
        ensure_admin_user(db)
        ensure_staff_user(db)
        ensure_products_variants_inventory(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
