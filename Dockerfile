FROM python:3.13-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev  \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

COPY uv.lock pyproject.toml ./

RUN export UV_PROJECT_ENVIRONMENT="/usr/local/" && \
    uv sync --no-dev --frozen --no-cache  && \
    uv cache clean

COPY ./src /app/src

# Runtime stage
FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
ENV PYTHONPATH=/app/src
COPY --from=builder /usr/local /usr/local
COPY --from=builder /app /app
COPY --from=builder /bin/uv /bin/uv

EXPOSE 8000

CMD ["python", "-m", "service.cli", "start-service", "--host", "0.0.0.0", "--port", "8000", "--no-load-env"]