from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.db_retry import retry_on_transient

# --- Sync engine (for Alembic migrations) ---
_connect_args: dict = {}
if settings.DB_HOSTADDR:
    _connect_args["hostaddr"] = settings.DB_HOSTADDR
_engine_kw: dict = {
    "future": True,
    "pool_size": settings.DB_POOL_SIZE,
    "max_overflow": settings.DB_MAX_OVERFLOW,
    "pool_pre_ping": settings.DB_POOL_PRE_PING,
    "pool_recycle": settings.DB_POOL_RECYCLE_SECONDS,
}
_db_url = settings.get_database_url()

engine = create_engine(
    _db_url,
    connect_args=_connect_args,
    **_engine_kw,
)


class RetryingSession(Session):
    """Session that retries execute/commit on transient DB errors."""

    @retry_on_transient()
    def execute(self, *args, **kwargs):
        return super().execute(*args, **kwargs)

    @retry_on_transient()
    def commit(self):
        return super().commit()


SessionLocal = sessionmaker(
    bind=engine,
    class_=RetryingSession,
    autoflush=False,
    autocommit=False,
    future=True,
)

# --- Async engine (for app runtime) ---
_async_url = settings.get_async_database_url()
_async_connect_args = settings.async_db_connect_args()
# In test env use NullPool so each request gets a new connection in the current event loop (avoids "attached to a different loop").
_async_engine_kw: dict = {
    "future": True,
    "pool_pre_ping": settings.DB_POOL_PRE_PING,
    "connect_args": _async_connect_args,
}
if settings.ENV == "test":
    _async_engine_kw["poolclass"] = NullPool
else:
    _async_engine_kw["pool_size"] = settings.DB_POOL_SIZE
    _async_engine_kw["max_overflow"] = settings.DB_MAX_OVERFLOW
    _async_engine_kw["pool_recycle"] = settings.DB_POOL_RECYCLE_SECONDS
async_engine = create_async_engine(_async_url, **_async_engine_kw)


class AsyncRetryingSession(AsyncSession):
    """Async session that retries execute/commit on transient DB errors."""

    @retry_on_transient()
    async def execute(self, *args, **kwargs):
        return await super().execute(*args, **kwargs)

    @retry_on_transient()
    async def commit(self):
        return await super().commit()


AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncRetryingSession,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    future=True,
)
