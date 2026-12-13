# Persistence and data integrity

Follow the [service guide](../../../AGENTS.md). Before running tests use the
[disposable database preflight](../../../tests/AGENTS.md). For table, index,
constraint or enum changes also follow [migrations](../../alembic/AGENTS.md).

## Trace transaction boundaries

- `service_dal.py` groups the domain DALs on one async session. Reuse
  `service_dal_depends` in routers. `get_service_dal` commits after a successful
  yield, but several write methods also commit internally. Inspect the actual
  call path before assuming that a later failure rolls back earlier work.
- `../utils/init_db.py` handles engine/session reuse, rollback and close.
  Keep parallel tasks on independent sessions. Avoid holding a checkout while
  waiting on providers, generating audio or streaming to a slow client. For
  work outliving a request, establish who owns and closes its session.
- Use explicit query projections where only IDs, flags or text are needed.
  Check query counts and transferred data on both cold and warm paths. Avoid
  row-by-row translation lookups and loading MP3s just to check readiness.

## Keys and concurrency

- `tables/places.py`: `(provider_id, provider)` identifies a source record.
  `places_dal.py` bulk writes can return only newly processed translations.
  `routers/location.py` in the parent package also resolves existing IDs.
  Do not assign IDs by matching display names or assuming every insert wins.
  Test overlapping batches `[A, B]` and `[B, C]`: B must have one ID and
  neither A nor C may be lost on a conflict.
- `tables/place_translations.py`: unique `(place_id, language)`. Check missing
  translations, two simultaneous additions and fallback reads. A fallback
  name is not a new translation in the requested language.
- `places_history_dal.py`: filter by user and time, select the latest visit
  per place, then order and limit. For visits A, A, B a count of two must
  still include B. Keep translation lookups batched and scoped to those IDs.
- `gwn_ai_dal.py` is the actual file for `GenAiDAL`. The active-row key is
  `(place_id, language) WHERE deleted_at IS NULL`. Keep the upsert conflict
  target aligned with the index. Writers update only the artifacts they
  produced; narration must not erase the summary or vice versa. Blank summary,
  deleted row and missing audio are different states. `is_guide_speech_ready`
  selects an ID; the completed-summary helper currently reads a full row.
- Keep user and refresh-token changes scoped to the authenticated identity.
  Test expired, revoked and replaced records as well as the active case.

Add tests in `tests/db/` from the service root, plus the consuming route for
observable changes. Check audit timestamps, soft-delete behavior and behavior
after a conflict, not just the first successful insert.
