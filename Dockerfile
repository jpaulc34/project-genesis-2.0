FROM python:3.12-slim

# Prevent python from writing pyc files
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install system deps
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app, Alembic, and scripts (entrypoint runs migrations then starts server by ENV)
COPY ./app ./app
COPY alembic.ini .
COPY ./alembic ./alembic
COPY ./scripts ./scripts
RUN chmod +x /app/scripts/entrypoint.sh

# Create non-root user and give ownership so entrypoint can run
RUN adduser --disabled-password --gecos "" appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Entrypoint: run via sh so we don't rely on script execute bit (avoids permission denied)
ENTRYPOINT ["/bin/sh", "/app/scripts/entrypoint.sh"]
