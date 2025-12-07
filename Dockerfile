FROM python:3.13-slim AS builder

ENV PORT=8000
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

RUN useradd -m appuser
USER appuser

EXPOSE ${PORT}

CMD ["fastapi", "run", "/app/src/service/main.py", "--proxy-headers", "--port", "${PORT}"]