# Backend image: FastAPI + research core, migrated and seeded on start.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CS_BACKEND_HOME=/app/backend/var

WORKDIR /app

# System deps kept minimal; psycopg[binary] ships its own libpq.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install the research core + API extra first (layer caching).
COPY pyproject.toml README.md ./
COPY src ./src
COPY backend ./backend
COPY alembic.ini ./

RUN pip install --upgrade pip \
    && pip install -e ".[api]" \
    && pip install "sqlalchemy>=2.0" "alembic>=1.13" "psycopg[binary]>=3.1" bcrypt PyJWT

COPY backend/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/docker-entrypoint.sh"]
