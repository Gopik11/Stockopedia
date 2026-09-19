# Production image for the StockNova backend. Multi-stage so the final image
# doesn't carry pip's build cache or wheel files.
FROM python:3.12-slim AS builder

WORKDIR /build

# psycopg (PostgreSQL driver) needs libpq headers to build against; gcc for
# any package that falls back to a source build if a prebuilt wheel isn't
# available for this exact platform.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 appuser

COPY --from=builder /root/.local /home/appuser/.local
COPY . .
RUN chown -R appuser:appuser /app

USER appuser
ENV PATH=/home/appuser/.local/bin:$PATH
ENV PYTHONUNBUFFERED=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import httpx; httpx.get('http://127.0.0.1:8000/health', timeout=3).raise_for_status()"

# No --reload here — that's a dev-only flag (`docker-compose.override.yml`
# below adds it back for local development). Real deployments should also run
# `alembic upgrade head` before this starts, which is why it's a separate
# step in the compose files rather than baked into this CMD.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
