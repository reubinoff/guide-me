# Guide Me

Guide Me is a mobile travel guide. A user discovers nearby places, opens a written
guide, and can choose to hear it. The React PWA and the Python API are independently
built and tested. There is no root package manager or combined build.

## Start here

1. Check `git status -sb` and the relevant diff. Preserve local work. Use the
   current request as the scope; a review or diagnosis alone is not an edit request.
2. Read this file, then the guides on the path to the files you will touch.
   More specific instructions apply within their directory. For changes crossing
   boundaries, read both sides, including the tests.
3. Trace one real caller through the implementation before changing it. Choose a
   concrete example that fails today and keep its regression test with the fix.
   [The review](tasks/plan.md) and [checklist](tasks/todo.md) describe an earlier
   baseline, not current status or permission to start unrelated work.

## Find the right starting point

- **Screens, navigation, localization, playback:** [client](client/AGENTS.md).
  Start at `client/src/pages/HomePage/HomePage.tsx`.
- **HTTP contracts, IDs, cookies, streamed bytes:** [client API](client/src/api/AGENTS.md)
  and [service](service/AGENTS.md). Check the router, response model, client adapter
  and UI consumer together. Client types are maintained by hand.
- **Discovery and enrichment:** [places](service/src/service/logic/places/AGENTS.md).
- **Prompts, written guides and narration:** [GenAI](service/src/service/logic/genai/AGENTS.md).
- **Queries and persistence:** [database](service/src/service/db/AGENTS.md).
  For schema changes also read [migrations](service/src/alembic/AGENTS.md).
- **Before any backend test:** [test safety](service/tests/AGENTS.md). Even a
  single unit test can drop tables. Never use a development database.
- **Automation and check selection:** [workflows](.github/workflows/AGENTS.md).

## Product rules

- Opening a grid tile, a recent place or a shared link starts written details
  immediately. **Zero narration requests before Listen**, including readiness
  checks and cached audio retrieval. Speech failure must not block reading.
- Use the internal numeric place ID for sharing, history references and guide
  requests. Provider IDs are strings scoped to a provider. Never substitute one
  for the other, even if a provider ID looks numeric.
- Keep the user's saved language consistent across search, history, details and
  audio. Test English → Hebrew → English without requiring another sign-in.
  A stale response must not replace a newer selection or language.
- Treat location, visit history, identity and generated content as private. Use
  synthetic fixtures. Do not print credentials, dump environment files, or
  include personal data in diagnostics, screenshots or commits.

## Working agreements

- Keep changes scoped. Use Node 26 and Yarn Classic in `client/`, Python 3.15
  and uv in `service/`. Follow the app's own manifest, lockfile and workflow.
  Do not introduce a second toolchain, regenerate unrelated files or apply
  conventions from another workspace.
- Default to local, offline verification with fake external providers. Do not
  call paid APIs, change live data, provision infrastructure or deploy without
  explicit authorization. Local startup can run migrations.
- **GitHub identity: `reubinoff` only**, repository `reubinoff/guide-me`.
  Check the remote and verify the active GitHub CLI login before remote work.
  Push access and CLI identity can differ. If the identity is wrong or access
  is denied, stop and request the correct sign-in. Never search credential stores,
  switch global accounts, fork elsewhere or use a work account as a workaround.
- Commit, push, open a PR or merge only when requested. Before committing code,
  run `prime lint full` from `service/` as required by the maintainer. It can
  rewrite files; inspect the diff and rerun the affected repository checks
  afterwards. If unavailable, report it before committing. Do not skip hooks.

## Verify and hand off

Run focused tests first, then the affected app's checks below. For a wire change,
run both and verify the same example end to end. Keep old consumers working
until the compatible service change is available.

- `client/`: `yarn lint`, `yarn test:run`, `yarn build`.
- `service/`: `uv run --no-sync cli lint`, then, **only after the
  [database preflight](service/tests/AGENTS.md)**, `uv run --no-sync pytest`.
- Documentation only: check relative links, command working directories, paths
  and examples against the current tree. No database or cloud access is needed.

Review the final diff, including new files and generated changes. Report what
changed, what actually ran, and any unverified behavior, migration or rollout
constraints. Distinguish local checks from CI. Update the nearest guide when a
command, safety boundary or contract changes; keep historical progress out of it.
