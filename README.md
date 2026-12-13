# Guide Me

Guide Me finds nearby places and offers written and spoken guides. The
[React client](client/README.md) and [Python service](service/README.md)
have separate dependencies, builds, and CI workflows.

## Client

Use Node 24 (`client/.nvmrc`) and Yarn Classic.

```sh
cd client
yarn install --frozen-lockfile
yarn lint
yarn test:run
yarn build
```

Run `yarn dev` for the development server.

## Service

Use Python 3.13 and uv. Building psycopg2 requires PostgreSQL development
headers and `pg_config`. On macOS with Homebrew, you may need
`export LDFLAGS="-L$(brew --prefix openssl@3)/lib"` before syncing.

```sh
cd service
uv sync --locked
uv run --no-sync cli lint
```

Tests drop and recreate tables. Use a **disposable** database matching
`service/tests/test.env`, with no development or production database
environment variables set. Start it in a separate terminal:

```sh
docker run --rm --name guide-me-test -p 127.0.0.1:5452:5432 \
  -e POSTGRES_USER=guideme -e POSTGRES_PASSWORD=guideme \
  -e POSTGRES_DB=guide-me-test pgvector/pgvector:pg16
```

Once PostgreSQL is ready, run `uv run --no-sync pytest` from `service/`.
Stop the container with `docker stop guide-me-test`.

## CI

On pull requests and pushes to `main` or `develop`, each workflow runs
only for changes in its own directory or its own workflow file:

- [Client CI](.github/workflows/client-ci.yml): ESLint, Vitest, TypeScript and production build.
- [Service CI](.github/workflows/service-ci.yml): ty, mypy, Ruff, and pytest with a fresh PostgreSQL instance.

Both run for a change spanning both apps. Neither publishes images or deploys.
No cloud credentials are required. To enable the optional local hooks, run
`uv run --directory service --locked pre-commit install` from the repository root.
