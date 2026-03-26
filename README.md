# RJR Autoparts API

FastAPI-based API for autoparts store: inventory, reports, products, POS.

---

## Local setup with Docker

Use Docker and Docker Compose to run the API, PostgreSQL, and Redis on your machine.

### Prerequisites

- **Docker** (Desktop or Engine)
- **Docker Compose** (v2+; often bundled with Docker Desktop)

### 1. Clone and enter the project

```bash
git clone <repository-url>
cd project_genesis_2.0
```

### 2. Environment file

Create a `.env` file in the project root. You can copy from the example and edit:

```bash
cp .env.example .env
```

For **local Docker**, the compose file already sets `DATABASE_URL` and `REDIS_URL` to the Postgres and Redis services. In `.env` you only need to set:

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | Yes | At least 16 characters (e.g. a long random string) |
| `ADMIN_EMAIL` | Yes | Email for the admin user (used by fixtures) |
| `ADMIN_NAME` | Yes | Display name for the admin user |
| `ADMIN_PASSWORD` | Yes | Password for the admin user |

**Minimal `.env` for local Docker:**

```env
ENV=dev
SECRET_KEY=your-secret-key-at-least-16-characters
ADMIN_EMAIL=admin@example.com
ADMIN_NAME=Admin
ADMIN_PASSWORD=your-secure-password
```

### 3. Build and start

```bash
make build          # Build Docker images
make up             # Start API, Postgres, and Redis in the background
```

Or in one step:

```bash
make build-up
```

Migrations run automatically when the API container starts. On first run, wait a few seconds for Postgres and Redis to become healthy.

### 4. (Optional) Load fixtures

Load permissions and the admin user (idempotent):

```bash
make load-fixtures
```

### 5. Verify

- **API:** http://localhost:8000  
- **Interactive docs (Swagger):** http://localhost:8000/docs  
- **ReDoc:** http://localhost:8000/redoc  
- **Health:** http://localhost:8000/health/live  

### 6. Stop services

```bash
make down
```

---

## Setup (all environments)

If you need to run migrations manually (e.g. after adding a new migration), or use a custom database URL:

### Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | Yes* | PostgreSQL connection string, e.g. `postgresql+psycopg://user:pass@host:5432/dbname`. *Omitted in local Docker; compose sets it. |
| `SECRET_KEY` | Yes | At least 16 characters (32+ recommended for production) |
| `ADMIN_EMAIL` | Yes | Email for the admin user (used by fixtures) |
| `ADMIN_NAME` | Yes | Display name for the admin user |
| `ADMIN_PASSWORD` | Yes | Password for the admin user |

**Optional:** `ENV`, `CORS_ORIGINS`, `LOG_LEVEL`, `REDIS_URL`, etc. See **Production, security & scalability** below.

**Example `.env` (when not using default Docker DB):**

```env
DATABASE_URL=postgresql+psycopg://user:password@host:5432/dbname
SECRET_KEY=your-secret-key-at-least-16-characters
ADMIN_EMAIL=admin@example.com
ADMIN_NAME=Admin
ADMIN_PASSWORD=your-secure-password
```

### Run migrations manually

```bash
docker compose run --rm api alembic upgrade head
```

Redis is available at `redis://redis:6379/0` inside the Docker network.

---

## Makefile commands

| Command | Description |
|---------|-------------|
| `make build` | Build Docker images (no cache) |
| `make up` | Start containers (dev: volume + reload) |
| `make up-prod` | Start in prod mode (no volume; set `ENV=prod` in .env) |
| `make down` | Stop and remove containers |
| `make build-up` | Build and start in one go |
| `make migrate` | Run Alembic migrations manually (entrypoint also runs them on start) |
| `make migrate-down` | Rollback one migration |
| `make migrate-revision msg="description"` | Create a new migration |
| `make migrate-history` | Show migration history |
| `make migrate-current` | Show current migration |
| `make load-fixtures` | Load fixture data (permissions, admin user) — requires running containers |
| `make test` | Run full test suite (Docker) |
| `make test-local` | Run full test suite locally |
| `make test-unit` | Run unit tests only (no DB) |

---

## Tests

**Prerequisites:** Run `alembic upgrade head` and `make load-fixtures` (or ensure Admin/Staff users exist).

```bash
# Full suite (Docker)
make test

# Full suite (local)
make test-local

# Unit tests only (no DB, fast)
make test-unit
```

**Test coverage:**
- **Core:** security (hash/verify password, JWT), permissions (can_read, can_write)
- **CRUD:** user, product, inventory, order, role
- **API:** auth, users, products, orders, dashboard, inventory
- **Schemas:** Pydantic validation

Uses `DATABASE_URL` and `SECRET_KEY` from `.env`. Tests are idempotent and use unique identifiers to avoid conflicts.

---

## Migrations (Alembic)

Tables are created and updated via Alembic. The database URL is read from `.env`.

- **Upgrade:** `docker compose run --rm api alembic upgrade head`
- **Create revision:** `docker compose run --rm api alembic revision --autogenerate -m "description"`
- **History:** `docker compose run --rm api alembic history`
- **Current:** `docker compose run --rm api alembic current`

---

## Deploy to production (Docker)

You can deploy the same Docker setup to prod by using **ENV=prod** and the prod compose file. Migrations run automatically on container start; the entrypoint starts **gunicorn** (prod) instead of uvicorn with reload (dev).

### 1. Prepare production `.env` on the server

Create a `.env` on the **production server** (or inject via your orchestrator). At minimum:

| Variable | Production value |
|----------|------------------|
| `ENV` | `prod` |
| `SECRET_KEY` | **32+ characters**, strong random value |
| `DATABASE_URL` | Your production Postgres (e.g. RDS, managed Postgres) |
| `REDIS_URL` | Your production Redis (or leave default if Redis runs in same compose) |
| `CORS_ORIGINS` | Your frontend origin(s), e.g. `https://app.example.com` (no `*` in prod) |
| `ADMIN_EMAIL`, `ADMIN_NAME`, `ADMIN_PASSWORD` | Real admin credentials |

Optional: `DB_SSLMODE=require`, `DB_POOL_SIZE`, etc. See `.env.example`.

### 2. Deploy on a single server (Docker Compose)

On the **production host** (with Docker and Docker Compose installed):

```bash
# Clone or copy the repo (code + docker-compose files + .env)
cd /path/to/project_genesis_2.0

# Build images
docker compose build --no-cache

# Start in prod mode (no volume mount; ENV=prod → gunicorn + migrations on start)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Or use Make
make up-prod
```

- **API** will be on port 8000 (or map via `ports` in compose).
- Put a **reverse proxy** (e.g. Nginx, Caddy, Traefik) in front for TLS and hostname.
- **Postgres/Redis:** Either run them in the same compose (as in `docker-compose.yml`) or set `DATABASE_URL` / `REDIS_URL` in `.env` to external services and remove those services from the compose stack.

### 3. Deploy via image registry (e.g. CI/CD)

Build and push the image from your machine or CI, then on the **production server** pull and run:

```bash
# Build and push (example: Docker Hub)
docker build -t your-registry/rjr-autoparts-api:latest .
docker push your-registry/rjr-autoparts-api:latest
```

On the **production server**, use a compose file that uses the image instead of `build: .`:

```yaml
# docker-compose.prod.yml (extend your base)
services:
  api:
    image: your-registry/rjr-autoparts-api:latest
    volumes: []
```

Then:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Ensure `.env` on the server has `ENV=prod` and production values.

### Summary

| Step | Action |
|------|--------|
| 1 | Set `ENV=prod` and production secrets in `.env` on the server |
| 2 | Build: `docker compose build` (or pull from registry) |
| 3 | Start: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d` or `make up-prod` |
| 4 | Put a reverse proxy in front for HTTPS; use `/health/live` and `/health/ready` for probes |

Migrations run automatically when the container starts; no separate migrate step needed.

---

## Production, security & scalability

- **Config:** `ENV` = `dev` \| `staging` \| `prod` \| `test`. In non-dev, `SECRET_KEY` must be at least 32 characters. Set `CORS_ORIGINS` (comma-separated) or `*` for allow-all (avoid in prod).
- **Security:** CORS, security headers (X-Content-Type-Options, X-Frame-Options, HSTS in prod), rate limiting (login), request IDs for tracing. In prod, `/docs` and `/redoc` are disabled.
- **Health:** `GET /health/live` (liveness) and `GET /health/ready` (readiness; checks DB, returns 503 if down) for load balancers and orchestrators.
- **DB:** Async SQLAlchemy with asyncpg (PostgreSQL). Connection pooling, retries on transient errors. Graceful shutdown disposes the async engine.
- **Redis:** Optional cache for products, dashboard (set `REDIS_URL`; empty = disabled). Docker Compose includes Redis.
- **Errors:** Global exception handlers return consistent JSON; 500 responses never leak stack traces in prod (use `request_id` for correlation).
- **Logging:** `LOG_LEVEL`; request logging includes method, path, status, duration, and request ID.
