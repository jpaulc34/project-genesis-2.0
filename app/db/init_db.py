from pathlib import Path

from alembic import command
from alembic.config import Config

from app.core.config import settings

# Project root (parent of app/)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def init_db() -> None:
    """Run Alembic migrations (creates/updates tables programmatically)."""
    alembic_cfg = Config(str(_PROJECT_ROOT / "alembic.ini"))
    # Ensure we use the app's DATABASE_URL (e.g. from .env / Docker)
    alembic_cfg.set_main_option("sqlalchemy.url", settings.get_database_url())
    command.upgrade(alembic_cfg, "head")
