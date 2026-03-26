import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.core.config import settings
from app.core.logging_config import setup_logging, get_logger
from app.core.rate_limit import limiter
from app.core.middleware import (
    SecurityHeadersMiddleware,
    RequestIdMiddleware,
    BodySizeLimitMiddleware,
    ApiRateLimitMiddleware,
)
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.api.routes import api_router
from app.db.session import engine, async_engine

try:
    from app.api.routes.health import router as health_router
except ModuleNotFoundError:
    # Fallback when health.py is missing (e.g. old Docker image); rebuild to get full health checks
    from fastapi import APIRouter
    health_router = APIRouter(prefix="/health", tags=["health"])
    @health_router.get("/live")
    def _live(): return {"status": "ok"}
    @health_router.get("/ready")
    def _ready(): return {"status": "degraded", "database": "disconnected"}

setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting")
    yield
    logger.info("Application shutting down")
    if settings.ENV != "test":
        await async_engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    description="API for autoparts store: inventory, reports, products, POS. "
    "Errors return JSON with `detail`, `code` (e.g. NOT_FOUND, VALIDATION_ERROR), and optional `request_id`.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    responses={
        401: {"description": "Unauthorized", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
        403: {"description": "Forbidden", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
        404: {"description": "Not found", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
        422: {"description": "Validation error", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
        429: {"description": "Too many requests", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
        500: {"description": "Internal server error", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/ApiError"}}}},
    },
)

app.state.limiter = limiter
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(BodySizeLimitMiddleware)
app.add_middleware(ApiRateLimitMiddleware)
# RequestId last so it runs first and is set before any middleware may return 4xx/5xx
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000
    rid = getattr(request.state, "request_id", "")
    logger.info(
        "%s %s %s %.2fms %s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        f"request_id={rid}" if rid else "",
    )
    return response


app.include_router(health_router)
app.include_router(api_router, prefix="/api/v1")
