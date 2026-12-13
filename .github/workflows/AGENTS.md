# Guide Me CI

Follow the [root guide](../../AGENTS.md), especially the `reubinoff`-only
GitHub rule. Keep these workflows independent, read-only and free of
deployment, image publishing, live providers and cloud credentials.

## Trigger contract

Both workflows filter pull requests by path. Pushes additionally require
`main` or `develop`. Each watches its own app tree and **its own YAML file**.
When editing filters, check these cases:

- `client/**` or `client-ci.yml` alone → Client CI.
- `service/**` or `service-ci.yml` alone → Service CI.
- Files on both sides → both workflows.
- Root documentation alone → neither. A guide inside an app counts as an
  app change. A feature-branch push alone is not a push trigger.

Preserve `contents: read`, checkout without persisted credentials and
concurrency grouped by workflow and ref. Never let one app cancel the other.
Review root [pre-commit hooks](../../.pre-commit-config.yaml) when changing
commands. Hooks are not a replacement for CI.

## Reproduce a check

- [Client CI](client-ci.yml) runs from `client/`. Follow the
  [client guide](../../client/AGENTS.md): `.nvmrc`, frozen Yarn install,
  ESLint, Vitest and the production build including TypeScript. Cache keys
  follow `client/yarn.lock`.
- [Service CI](service-ci.yml) runs from `service/`. Follow the
  [service guide](../../service/AGENTS.md): `.python-version`, locked uv
  sync, CLI lint, fresh database upgrade, full pytest and app import with
  `health_check` resolving to `/health`. Cache keys follow `service/uv.lock`.
- Preserve the isolated PostgreSQL service, readiness check and exact
  [test target](../../service/tests/AGENTS.md). Load dummy provider settings
  **before imports** in both the migration and app checks. Each step starts
  a new process. A successful metadata-based test setup does not prove that
  the migration chain works.

When changing YAML, check syntax, event filters, working directories and
lockfile paths, then run the affected commands locally where safe. When
asked to verify remote CI, check the intended repository, PR head commit
and each expected workflow. Do not report missing, skipped, cancelled,
pending or previous-commit checks as passing. Report deployment separately
if it is out of scope.
