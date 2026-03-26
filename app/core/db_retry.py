"""Retry logic for transient database errors."""

from sqlalchemy.exc import OperationalError, InterfaceError, DBAPIError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception,
)

from app.core.logging_config import get_logger

logger = get_logger(__name__)

# PostgreSQL retryable error codes
# 08xxx: connection errors, 40001: deadlock, 40003: serialization failure
RETRYABLE_PG_CODES = frozenset(("40001", "40003", "40P01", "53300", "57P01", "57P02", "57P03"))
RETRYABLE_PG_PREFIX = "08"  # 08xxx connection exception class


def is_retryable_db_error(exc: BaseException) -> bool:
    """Return True if the exception is a transient DB error worth retrying."""
    if isinstance(exc, (OperationalError, InterfaceError)):
        return True
    if isinstance(exc, DBAPIError) and exc.orig is not None:
        orig = exc.orig
        pgcode = getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)
        if pgcode:
            return pgcode in RETRYABLE_PG_CODES or str(pgcode).startswith(RETRYABLE_PG_PREFIX)
        # Generic connection/transaction errors
        return True
    return False


def retry_on_transient(max_attempts: int = 3, min_wait: float = 0.1, max_wait: float = 2.0):
    """Tenacity retry decorator for transient DB errors."""
    return retry(
        retry=retry_if_exception(is_retryable_db_error),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=min_wait, max=max_wait),
        reraise=True,
        before_sleep=lambda rs: logger.warning(
            "Transient DB error, retrying (%s/%s): %s",
            rs.attempt_number,
            max_attempts,
            rs.outcome.exception(),
        ),
    )
