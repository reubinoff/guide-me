ARG PYTHON_VERSION=3.15
FROM python:${PYTHON_VERSION}-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev  \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY uv.lock pyproject.toml ./

RUN UV_PROJECT_ENVIRONMENT=/usr/local uv sync --no-dev --locked --no-install-project --no-cache

COPY ./src /app/src

# Runtime stage
FROM python:${PYTHON_VERSION}-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONPATH=/app/src \
    UV_PROJECT_ENVIRONMENT=/usr/local
COPY --from=builder /usr/local /usr/local
COPY --from=builder /app /app
COPY --from=builder /bin/uv /bin/uv

EXPOSE 8000

CMD ["python", "-m", "service.cli", "start-service", "--host", "0.0.0.0", "--port", "8000", "--no-load-env"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1
