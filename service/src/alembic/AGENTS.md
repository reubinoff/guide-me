# Schema migrations

Work from `service/`. Read the [service](../../AGENTS.md) and
[database](../service/db/AGENTS.md) instructions. Use this repository's
Alembic setup; migration scripts live in `versions/`.

## Before any database command

- Use a fresh, isolated, disposable PostgreSQL database. Follow the
  [test preflight](../../tests/AGENTS.md) and stop any concurrent test run.
  Do not use an existing developer or deployed database. Do not run cleanup
  SQL to make an unexpected schema look fresh.
- `alembic.ini` locates scripts; **`env.py` obtains the actual database URL
  from `get_config().db`**. Changing the URL in the ini file alone is not
  a safeguard. The CLI normally reloads `dev.env` with overrides. Alembic
  does not run the pytest guard.
- For a local rehearsal, use the environment setup in
  [Service CI](../../../.github/workflows/service-ci.yml) before importing
  the service: load the dummy settings from `tests/test.env`, set only the
  disposable database target, and call `assert_disposable_database(get_config().db)`
  in that process before launching the migration subprocess with the same
  environment. A previous preflight subprocess does **not** export settings
  back to the shell. If uncertain, limit work to review.

## Make and review a revision

1. Update the table definition and imports in
   [tables/__init__.py](../service/db/tables/__init__.py). `env.py` reads
   `SQLModel.metadata` via `service.db`. A missing import can look like a
   dropped table.
2. Inspect revision IDs and `down_revision`, not filename order. Start
   from the existing migrated head, not a schema built by pytest. In the
   verified environment above, the project command for a draft is
   `uv run --no-sync cli alembic generate --no-load-env -m "describe change"`.
3. Review both directions by hand. Verify the parent, one intended head,
   nullability, defaults, index names and predicates, enum changes, data
   backfills and lock impact. Reject unrelated drops or recreation. Add a
   forward revision instead of silently changing an already applied one.
4. Plan for existing rows before enforcing a constraint. For example,
   [the active guide index](versions/261213_1152_unique_gen_ai_results_place_language.py)
   ranks duplicates and soft-deletes losing rows. It does **not** combine
   artifacts; dropping that index does not undo the data change.

## Prove the change

Exercise blank database → head and previous revision with representative
rows → head. Use the guarded migration pattern in
[the nullable-picture test](../../tests/db/test_users_picture_nullable_migration.py).
Assert actual schema and surviving data, then exercise the DAL. Check the
downgrade and re-upgrade on disposable data when reversible; otherwise explain
what a rollback cannot restore. Report compatibility with old and new app
versions: `cli start-service` upgrades before serving. Never run deployment
or a live rollback as part of local verification.
