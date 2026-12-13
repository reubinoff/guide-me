# Backend tests — destructive by default

Work from `service/`, not `service/tests/`. Follow the [service guide](../AGENTS.md).

## Database preflight

`conftest.py` drops and recreates tables **before every test**, including
logic tests. `db/test_users_picture_nullable_migration.py` drops the entire
`public` schema. Neither `-k` nor `--no-cov` avoids this. Never run two test
processes, a server or a migration concurrently against this database.

1. Use a clean shell without inherited database or real provider settings.
   `tests/test.env` supplies dummy settings but does not override existing
   variables. A nested `DB` setting can also affect resolution. Never dump the
   environment or a connection string.
2. Use a disposable PostgreSQL instance you can identify. See the
   [container command](../../README.md#service) in the root README. Confirm the
   process on the port belongs to that disposable instance, **not a tunnel**.
   If the port is occupied by an unknown process, stop. Do not kill it, reuse
   it or weaken the guard. Stop only a container you started.
3. Confirm exactly `localhost:5452`, database `guide-me-test`, user `guideme`.
   This read-only check loads settings like `conftest.py` and does not connect:

   ```sh
   uv run --no-sync python - <<'PY'
   from pathlib import Path
   from dotenv import load_dotenv
   load_dotenv(Path("tests/test.env"))
   from service.config import get_config
   from service.utils.test_db_guard import assert_disposable_database
   assert_disposable_database(get_config().db)
   PY
   ```

   A match checks configuration, not ownership or disposability. If anything
   fails or the server is uncertain, do not run tests. Keep the
   [guard](../src/service/utils/test_db_guard.py) before every destructive
   setup, including standalone schema resets. Never catch and ignore a refusal.

## Choose the smallest useful run

Once the instance is ready and the preflight passed in the same environment:

```sh
uv run --no-sync pytest -c pyproject.toml --no-cov tests/routers/test_gen_ai.py
uv run --no-sync pytest
```

Replace the first path with the affected file or node ID. Pinning the root
config for focused runs avoids the different settings in `tests/pytest.ini`.
Keep coverage enabled for the full run. A focused pass does not prove CI
coverage or migration correctness.

## Test conventions

- Put regression cases under `auth/`, `routers/`, `logic/`, `db/`,
  `middleware/` or `utils/` beside similar cases. Reuse `fixtures.py` for
  sessions, users and places, `helpers.py` for authenticated requests and
  `mocks.py` plus `resources/` for deterministic provider responses.
- Mock OAuth, HTTP, model and speech boundaries before invoking code that can
  make a real request. Include failures and recovery. Restore patched globals,
  claims, clocks and caches. `conftest.py` closes provider sessions per test.
- Exercise database behavior on the guarded PostgreSQL instance. Use distinct
  sessions for competing requests, coordinate with events rather than sleeps
  and verify committed state from a fresh session. For migrations, test an
  actual upgrade, not just tables created by the fixture.
- `uv run --no-sync python -m tests.perf.baseline_workload` runs a standalone
  simulation with synthetic delays. Do not use it as evidence of real query,
  provider, network or rendering improvements. Measure the changed path with
  fixed inputs and report what was mocked.
