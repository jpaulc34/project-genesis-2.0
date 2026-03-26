"""Delete audit_log rows older than AUDIT_RETENTION_DAYS. Run via cron for production.

Uses AUDIT_RETENTION_DAYS from .env (default 30). Override with --days if needed.

Usage:
  python -m scripts.audit_retention [--days N] [--dry-run]

Example cron (daily at 2 AM, use .env retention):
  0 2 * * * cd /app && .venv/bin/python -m scripts.audit_retention
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text

from app.core.config import settings
from app.db.session import SessionLocal


def main() -> None:
    default_days = settings.AUDIT_RETENTION_DAYS
    parser = argparse.ArgumentParser(description="Prune old audit_log rows")
    parser.add_argument("--days", type=int, default=None, help=f"Delete rows older than this many days (default: from .env, {default_days})")
    parser.add_argument("--dry-run", action="store_true", help="Only report how many rows would be deleted")
    args = parser.parse_args()
    days = args.days if args.days is not None else default_days

    db = SessionLocal()
    try:
        # PostgreSQL: now() - :days * interval '1 day'
        result = db.execute(
            text("SELECT count(*) FROM audit_log WHERE created_at < now() - :days * interval '1 day'"),
            {"days": days},
        )
        count = result.scalar()
        if count == 0:
            print("No audit_log rows to delete.")
            return
        if args.dry_run:
            print(f"Would delete {count} audit_log row(s) older than {days} days.")
            return
        deleted = db.execute(
            text("DELETE FROM audit_log WHERE created_at < now() - :days * interval '1 day'"),
            {"days": days},
        )
        db.commit()
        print(f"Deleted {deleted.rowcount} audit_log row(s) older than {days} days.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
