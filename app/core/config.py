import ssl
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "RJR Autoparts API"
    ENV: Literal["dev", "staging", "prod", "test"] = "dev"
    SECRET_KEY: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # Short-lived; use refresh token for long sessions
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    DATABASE_URL: str
    LOG_LEVEL: str = "INFO"
    RATE_LIMIT_LOGIN: str = "5/minute"
    RATE_LIMIT_BOOTSTRAP: str = "3/minute"
    RATE_LIMIT_API: str = "100/minute"  # Global API rate limit per client
    MAX_BODY_SIZE_BYTES: int = 1_000_000  # 1 MB max request body
    IDEMPOTENCY_TTL_SECONDS: int = 86400  # 24h idempotency key retention

    # CORS: comma-separated origins, or "*" for allow-all (avoid in prod)
    CORS_ORIGINS: str
    # When True, trust X-Forwarded-For for client IP (rate limiting). Only enable behind a trusted proxy.
    TRUST_PROXY: bool = False
    # Security: require strong SECRET_KEY in non-dev
    SECRET_KEY_MIN_LENGTH: int = 32

    # DB connection pool (scalability & resilience)
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_PRE_PING: bool = True
    DB_POOL_RECYCLE_SECONDS: int = 3600
    # Postgres connection args: sslmode (disable for local Docker, require for remote)
    DB_SSLMODE: str = "disable"
    DB_HOSTADDR: str | None = None
    # When False, use SSL without cert verification (for self-signed certs in dev/test)
    DB_SSL_VERIFY: bool = True

    ADMIN_EMAIL: str
    ADMIN_NAME: str
    ADMIN_PASSWORD: str

    # Staff user for fixture (test Staff vs Admin access); optional, with dev defaults
    STAFF_EMAIL: str = "staff@example.com"
    STAFF_NAME: str = "Staff User"
    STAFF_PASSWORD: str = "staff-secret"

    # Audit: delete entries older than this many days (retention script)
    AUDIT_RETENTION_DAYS: int = 30

    # Redis (caching); empty = disabled
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL_SECONDS: int = 300  # 5 min default for cached data

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_secret_key(self):
        v = self.SECRET_KEY
        if not v or len(v) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters")
        if self.ENV != "dev" and len(v) < self.SECRET_KEY_MIN_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be at least {self.SECRET_KEY_MIN_LENGTH} characters when ENV={self.ENV}"
            )
        return self

    def cors_origins_list(self) -> list[str]:
        """Return CORS origins. In production, forbid '*' when allow_credentials=True (CORS spec rejects it)."""
        if self.CORS_ORIGINS.strip() == "*":
            if self.is_production:
                raise ValueError(
                    "CORS_ORIGINS='*' is not allowed in production when allow_credentials=True. "
                    "Specify explicit origins (e.g. https://yourdomain.com)."
                )
            return ["*"]
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.ENV == "prod"

    def get_database_url(self) -> str:
        """URL with sslmode in query string for Postgres (reliable for all drivers)."""
        url = self.DATABASE_URL
        sep = "&" if "?" in url else "?"
        if "sslmode=" not in url:
            url = f"{url}{sep}sslmode={self.DB_SSLMODE}"
        return url

    def get_async_database_url(self) -> str:
        """Derive async URL from DATABASE_URL. Strips sslmode (asyncpg rejects it); use connect_args.ssl instead."""
        url = self.get_database_url()
        if "sslmode=" in url:
            from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            qs.pop("sslmode", None)
            new_query = urlencode(qs, doseq=True)
            url = urlunparse(parsed._replace(query=new_query))
        prefix = "postgresql+psycopg://"
        if url.startswith(prefix):
            return "postgresql+asyncpg://" + url[len(prefix) :]
        if url.startswith("postgresql://"):
            return "postgresql+asyncpg://" + url[len("postgresql://") :]
        return url

    def async_db_connect_args(self) -> dict:
        """Connect args for asyncpg: ssl context when SSL required (asyncpg rejects sslmode kwarg)."""
        url = self.get_database_url()
        args: dict = {}
        if "sslmode=require" in url or "sslmode=verify-full" in url or "sslmode=verify-ca" in url:
            if not self.DB_SSL_VERIFY:
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                args["ssl"] = ctx
            else:
                args["ssl"] = True
        return args


settings = Settings()
