# Makefile
.PHONY: install run run-prod test build up up-prod run-data build-up down clean migrate migrate-exec migrate-down migrate-revision migrate-history migrate-current load-fixtures

# Dev: ENV=dev in .env, source mounted, entrypoint runs uvicorn --reload
# Prod: set ENV=prod in .env, then use up-prod / run-prod (no volume, entrypoint runs gunicorn)

build:
	docker compose build --no-cache

up:
	docker compose up -d

# Production: no volume mount; ENV=prod in .env makes entrypoint start gunicorn
up-prod:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d

run-data:
	docker compose run --rm api alembic stamp head

# Start stack: migrations run in entrypoint; dev uses volume + reload
run: up

# Start prod stack (set ENV=prod in .env first)
run-prod: up-prod

build-up: build up

down:
	docker compose down

# Remove stray api-run-* containers (from "docker compose run api" without --rm)
clean:
	docker ps -aq --filter "name=api-run-" | xargs docker rm -f 2>/dev/null || true

# Alembic (optional; entrypoint already runs upgrade head on container start)
# Use for one-off migration runs (creates temporary api-run-* container)
migrate:
	docker compose exec api alembic upgrade head

# Load fixture data: permissions, role_permissions, admin user (idempotent)
load-fixtures:
	docker compose exec api python -m scripts.load_fixtures

# Build, start stack, migrate via exec (no api-run-*), then load fixtures
build-up-load:
	make clean
	make build-up
	make migrate-exec
	make load-fixtures

migrate-down:
	docker compose exec api alembic downgrade -1

migrate-revision:
	@test -n "$(msg)" || (echo "Usage: make migrate-revision msg=\"description\"" && exit 1)
	docker compose run --rm api alembic revision --autogenerate -m "$(msg)"

migrate-history:
	docker compose run --rm api alembic history

migrate-current:
	docker compose run --rm api alembic current

test:
	docker compose exec -e ENV=test -e SECRET_KEY=test-secret-key-at-least-16-chars -e PYTHONPATH=/app api pytest tests/ -v

# Run a subset of tests in Docker (order, health, auth)
test-subset:
	docker compose run --rm -e ENV=test -e SECRET_KEY=test-secret-key-at-least-16-chars -e RATE_LIMIT_LOGIN=1000/minute -e PYTHONPATH=/app api pytest tests/test_crud_order.py tests/test_health.py tests/test_api_auth.py -v --tb=short

# Run tests locally (requires: alembic upgrade head, .env with DATABASE_URL)
test-local:
	python -m pytest tests/ -v --tb=short

# Run only unit tests (no DB) - fast feedback
test-unit:
	python -m pytest tests/test_core_security.py tests/test_core_permissions.py tests/test_schemas.py -v --tb=short

# Regenerate docs/openapi.json from the FastAPI app (run with venv active)
openapi-json:
	python -m scripts.openapi_dump
