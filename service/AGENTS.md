# Guide Me API

Read the [root guide](../AGENTS.md). Work from `service/` with Python 3.15
(`.python-version`) and uv. This directory is a standalone project. Keep
`pyproject.toml` and `uv.lock` together for intentional dependency changes.

## Setup and verification

```sh
uv sync --locked
uv run --no-sync cli lint
```

Building psycopg2 requires `pg_config` and PostgreSQL headers; see the
[root README](../README.md) for macOS setup. `cli lint` runs ty, mypy, Ruff
check without fixes and Ruff format in check mode. Plain Ruff can rewrite
files under this project's settings. Check the diff after formatting.

**Read [tests/AGENTS.md](tests/AGENTS.md) before running any pytest command.**
After verifying the disposable database, run `uv run --no-sync pytest` for
the CI suite. Do not run `cli db`, `cli seed` or app startup to prepare tests.

For a requested local server, verify the developer-supplied settings and target
database first. `uv run --no-sync cli start-service --host 127.0.0.1 --reload`
loads `dev.env` by default and **runs migrations before serving** on port
8000. `GET /health` is the lightweight smoke check. It doesn't prove the
database or providers are healthy. Do not start a server just to lint or test.

## Where a change belongs

Paths here are relative to `src/service/`.

- `main.py` assembles routers, CORS, exception handlers and lifespan. Export
  new routers in `routers/__init__.py` and register them in `main.py`. Keep
  `health_check` at `/health` for CI and the container health check.
- `routers/` owns HTTP validation, dependencies, status codes and response
  formats. Put request/response types in `models/`. Trace `models/exceptions.py`
  and `middleware/exception_handler.py` before introducing a new error shape.
  Protect user data with `get_current_user`; derive identity from the request,
  not a client-supplied user ID.
- `routers/auth.py`, `routers/users.py`, `middleware/auth_middleware.py` and
  `logic/auth/` own sign-in, refresh, logout and preferences. Preserve the
  cookie flow and existing compatibility paths. Test rejected requests as
  well as success, refresh, logout and users without profile pictures.
- Use `logic/auth/preferred_language.py` for localized requests: persisted
  preference first, then token claim, then configured default. A profile
  update must work with the old token. Keep provider-specific language
  conversion at the boundary (`utils/language.py`).
- `routers/location.py` → [places logic](src/service/logic/places/AGENTS.md)
  handles nearby search. `routers/places.py` reads history and single places.
  `routers/gen_ai.py` → [guide generation](src/service/logic/genai/AGENTS.md)
  handles streaming, readiness and audio.
- Put queries in the [DAL](src/service/db/AGENTS.md), not in routers.
  Schema changes require [Alembic](src/alembic/AGENTS.md) and migration tests.

## Implementation rules

- Use typed signatures, small functions, minimal docstrings and existing
  async patterns. Keep blocking SDK work off the event loop. Bound external
  waits, propagate cancellation and clean up resources on failure.
- Catch expected failures specifically. When logging in an `except` block use
  `LOGGER.exception` with parameterized messages, not f-strings. Preserve
  existing tracing and exception causes. Never add raw provider payloads,
  coordinates, user details, credentials, prompt text or audio to logs.
- `config.py` caches `get_config()`; some modules resolve it on import.
  Establish settings before importing the app, routers, agent or migrations.
  When adding a required setting, supply a non-secret test value and verify
  both app and migration imports in [Service CI](../.github/workflows/service-ci.yml).
- For HTTP changes check the [browser adapter](../client/src/api/AGENTS.md)
  and add router and consumer tests. Compare field types, missing values,
  content type, status, and an unsuccessful response. There is no generated
  client step here. For a new required request format, ship compatible server
  handling before requiring it in the PWA.
