#!/bin/sh
set -e

# Apply migrations before starting the app (dev and prod)
echo "Running database migrations..."
alembic upgrade head

# Start server based on ENV from .env (dev | staging | prod | test)
# Prod: gunicorn with uvicorn workers (no reload). Dev: uvicorn with reload.
if [ "$ENV" = "prod" ]; then
  echo "Starting production server (gunicorn + uvicorn workers)..."
  exec gunicorn app.main:app \
    -k uvicorn.workers.UvicornWorker \
    -w 4 \
    -b 0.0.0.0:8000 \
    --access-logfile - \
    --error-logfile -
else
  echo "Starting development server (uvicorn with reload)..."
  exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
fi
