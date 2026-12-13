# Guide Me — review and improvement plan

13 December 2026 · [reviewed revision `c49c5ed`](https://github.com/reubinoff/guide-me/commit/c49c5ed8d4f67d2eb0cfa6652deedce2cfbaaf7056f52b07e0e0965ddd80a422) · [execution checklist](todo.md)

**Recommendation: keep the monorepo, React client, Python service and PostgreSQL.** Fix the guide experience before replacing infrastructure. A shared link can lose the place ID, narration can prevent a written guide from appearing, and a successful HTTP response can still contain incomplete text. None requires a rewrite.

**First three changes:** isolate destructive tests (01), fix the shared-place adapter (03), and stop serving blank cached guides (04). The client work can start immediately. Do not run the backend test suite with inherited database settings. Finish the P1 work before reconnecting paid providers for a public launch.

## What the review established

Scope: nearby discovery, geolocation, shared links, history, language, text and audio generation, playback, provider calls, database lifecycle, migrations, PWA behavior, tests, Docker, hooks and CI. The three local formatting edits did not change behavior. This was a review of the current application, not just the runtime upgrade.

- **Probe** means an isolated local check using real application code with synthetic inputs. No live database, browser, cloud account or paid provider was used. The earlier upgrade's passing suites are a baseline, not evidence that these scenarios pass. They were not rerun for this review.
- **Source** means the behavior follows from the cited code. **Race** requires particular timing. **Measure** means the work or risk is visible, but its frequency or latency has not been measured. **Choice** means the desired product behavior needs agreement.
- P0 = before running destructive tests. P1 = user-facing correctness and data integrity. P2 = performance and resilience. P3 = usability and maintenance. S = roughly 1–2 files; M = 3–5 files per change. Split client and server steps where specified. Dependencies are hard prerequisites, not a mandate to serialize unrelated work.

## P0 — Make verification safe

### 01 · Isolate the test database — S · no dependency · Probe

[`tests/conftest.py`](../service/tests/conftest.py#L19) loads settings and drops tables before each test; [`drop_tables`](../service/src/service/utils/init_db.py#L27) calls `drop_all`. A fictitious **top-level `DB` configuration** survived the same settings-loading sequence and became the selected target. Individual host/name overrides alone did not reproduce this in the local checkout. No connection was opened.

Use an explicitly provisioned disposable database. Reject an unexpected resolved host, port or name before any engine creation or destructive fixture; validate the actual target, not a substring such as “test”. Ensure cached engines cannot point elsewhere. Keep the [README](../README.md#L33) instructions consistent with CI.

**Pass:** a standalone preflight test with database operations mocked proves inherited, missing and mismatched settings produce zero DDL calls; the documented disposable target works. The preflight itself must run before the autouse fixture.

## P1 — Fix the guide journey

### 02 · Make migrations match the app — M · after 01 · Source

[`644bdad75668`](../service/src/alembic/versions/644bdad75668_places_and_users.py#L41) requires a picture; the [user model](../service/src/service/db/tables/users.py#L12) and [write path](../service/src/service/db/users_dal.py#L14) accept none. No subsequent migration changes that column. [CLI startup](../service/src/service/cli.py#L602) applies migrations, then [lifespan](../service/src/service/main.py#L32) creates missing tables from metadata. Metadata-only tests miss the discrepancy.

Add a forward migration, not an edit to published history. Test an empty database and an upgrade from the reviewed head. Make migrations the production schema authority; remove automatic app DDL only once every supported startup path runs migrations or checks the revision.

**Pass:** both paths can create and update a pictureless user, retain existing pictures, and start twice without schema changes. Run this in service CI on a separate disposable database.

### 03 · Restore shared links — M · no dependency · Probe + source

[`SinglePlaceResponse`](../service/src/service/models/places.py#L22) exposes numeric `place_id` and string `provider_id`, not `id`. [`getPlaceById`](../client/src/api/placesApi.ts#L278) casts it to the [different UI shape](../client/src/types/places.ts#L6). [HomePage](../client/src/pages/HomePage/HomePage.tsx#L59) sends `place.id` to narration. [Share](../client/src/components/PlaceCard/PlaceCard.tsx#L273) hardcodes the old hostname.

Map the single-place wire type to `Place` in the client API, keeping the backend compatible. Use the configured public origin or current origin. Validate the entire parameter as a positive integer. Consume the link once before starting long requests: the effect currently depends on a callback that changes with each details update.

**Pass:** a real-shaped fixture with `place_id: 123` and `provider_id: "abc"` opens once, requests guide 123 and reshares 123. Google Maps receives `"abc"` for a Google place; OSM uses coordinates without a Google ID. Bad links never start generation. Test direct and post-login navigation.

### 04 · Require actual text for a written-guide hit — M · after 01 · Probe

[`GenAiDAL`](../service/src/service/db/gwn_ai_dal.py#L21) initializes `summary=""`. [Details](../service/src/service/routers/gen_ai.py#L160) returns any row. With a speech-only row, the real generator yielded `['']` and skipped generation. [Non-normal completion](../service/src/service/logic/genai/genai_agent_guide.py#L48) can also lead to an empty row.

Treat text and audio readiness independently. Check for nonblank completed text at the text-read boundary, not in the shared row lookup used by writers. Skip incomplete saves. Update the [stream fake](../service/tests/mocks.py#L84), which accepts a finish reason but currently ignores it.

**Pass:** speech-first, details-first, empty legacy row, whitespace, truncated generation and normal cache hit all behave correctly. Failed output never replaces a good summary or counts as a completed visit.

**Checkpoint A:** 01–04 pass independently. Replay shared link → speech already cached → first written guide. No paid API calls.

### 05 · Make concurrent guide writes safe — M per step · after 02, 04 · Race

[Result rows](../service/src/service/db/tables/gen_ai_results.py#L8) have no active place/language uniqueness. [Read, create, commit, update](../service/src/service/db/gwn_ai_dal.py#L41) allows competing writers to create two rows. Actual duplicate counts are unknown.

1. Rehearse reconciliation on a copy: keep a complete summary and matching speech text/audio/duration together, record ambiguous conflicts for review, preserve superseded rows. Prevent writes during the final reconciliation/index switch or use a coordinated compatibility release.
2. Enforce one active row per place/language and atomically update just the supplied artifact. Handle simultaneous first writes and retain soft-deleted history. This guarantees a single record, **not** a single paid request; see 17.

**Pass:** two synchronized independent transactions writing text and audio leave one active row with both artifacts. A second language remains separate; invalidation and regeneration work. Rehearse restore before applying to existing data.

### 06 · Define the stream protocol — M per side · after 04 · Source

[Generation](../service/src/service/logic/genai/genai_agent_guide.py#L49) yields evolving snapshots; [the route](../service/src/service/routers/gen_ai.py#L193) writes them without separators. [The API reader](../client/src/api/placesApi.ts#L134) emits transport chunks and [the hook](../client/src/hooks/usePlaceDetails.ts#L49) replaces Markdown on each read. Splitting cached `Hello world` into two reads leaves `world`. Blindly appending snapshots also duplicates prefixes.

Introduce a negotiated, framed stream with snapshot, completion and failure records. Use the same protocol for cached and generated output. Buffer incomplete records across reads, flush UTF-8 decoding, and treat EOF without completion as retryable. Ship server support first, keep legacy plain text for installed clients during transition, then update the reader. Consider deltas later only if measured payload size warrants it.

**Pass:** one byte per read, many records per read, repeated final snapshot, Hebrew split within a character, embedded Markdown newlines and an interrupted stream. Completed UI text must equal the stored summary exactly; incomplete output must not be reusable.

### 07 · Make cancellation and retry reliable — M · after 06 · Source + race

[`usePlaceDetails`](../client/src/hooks/usePlaceDetails.ts#L16) reuses any non-streaming entry, including failures and cancellations. An old request's unconditional cleanup can remove a newer controller. [Back to grid](../client/src/pages/HomePage/HomePage.tsx#L149) retains partial text.

Track loading, complete, cancelled and failed states by place and language. Only the owning request can update or delete its entry. Abort on unmount/reset and display retry without discarding the card.

**Pass:** cancel halfway and reopen, error and retry, rapid A → B → A with delayed callbacks, and reopen after success. Only the last case reuses the previous completed result.

**Checkpoint B:** a cold guide, a cached guide and a retry all render identical complete text. Test both old-client/new-server and new-client/new-server combinations before retiring the old response.

### 08 · Decouple text from audio — M · after 03, 05, 07 · Source

[Shared, grid and recent selections](../client/src/pages/HomePage/HomePage.tsx#L76) all await the speech POST before starting details. One failure suppresses the other feature. Consolidate the three entry points into one selection operation with independent results. Start reading immediately; default to preparing narration on explicit user intent unless automatic preparation is required. Coordinate with 09 so an idle card does not poll for an unsubmitted job.

**Pass:** all three entry paths render text while speech submission is delayed or fails. There is no duplicate request on rerender. Record selection-to-first-text and speech requests per selection.

### 09 · Bound narration polling and playback — M · after 03 · Source + race

[`PlaceCard`](../client/src/components/PlaceCard/PlaceCard.tsx#L67) polls every five seconds without a deadline. Outstanding requests can finish after collapse. A slow [audio download](../client/src/components/PlaceCard/PlaceCard.tsx#L139) can start after the user leaves, or twice after a double tap.

Use one owned playback lifecycle: idle, submitted, ready, downloading, playing, failed. Poll only while pending, schedule after the previous response, pause when hidden, stop at a configurable deadline and provide retry. Invalidate late results, stop playback and release object URLs. A timeout means unknown, not confirmed provider failure.

**Pass:** fake timers prove at most one in-flight check, zero checks after terminal state, timeout or close, and no playback after a delayed download resolves on an unmounted card. Double taps create one player.

### 10 · Apply the selected language immediately — M per side · after 01, 07 · Source

The [client](../client/src/hooks/useLanguage.ts#L29) changes immediately; the [update endpoint](../service/src/service/routers/users.py#L30) persists the preference. [Location](../service/src/service/routers/location.py#L17), [history](../service/src/service/routers/places.py#L31) and [guides](../service/src/service/routers/gen_ai.py#L187) can still prefer an older language from sign-in.

Resolve the saved preference consistently for content requests, with an explicit fallback when unavailable. Avoid holding an extra read transaction while contacting providers. Refresh or invalidate client details, nearby results and recent data when language changes. Indicate an unsaved change if persistence fails.

**Pass:** one signed-in client switches EN → HE → EN without logging in again. Check nearby names where translations exist, history, text and voice, then sign in again. A failed save and out-of-order responses cannot silently show mixed languages.

**Checkpoint C:** test text alone, text plus audio, unavailable narration, repeated navigation and language changes on the same client.

### 11 · Return distinct recent places before limiting — M · after 01 · Probe

[History](../service/src/service/db/places_history_dal.py#L126) loads `max(count × 5, 20)` visits before deduplicating. With 50 visits to A and one older visit to B, the real method using a fake query executor returned only A for `count=10`.

Select each place's newest eligible visit, then order and limit with a stable tie-breaker. Keep the visit log intact. Bound positive `count`; confirm a sensible maximum with the client.

**Pass:** the 51-visit fixture returns A, B on PostgreSQL. Verify equal timestamps, language fallback, date cutoff, fewer than requested and invalid counts. Compare query plans before adding an index.

### 12 · Make overlapping searches idempotent — M · after 02 · Race

[Bulk persistence](../service/src/service/db/places_dal.py#L74) reads then inserts places and translations, matches returned rows positionally, and [the route](../service/src/service/routers/location.py#L64) fetches IDs again. Simultaneous discoveries can collide with unique keys.

Deduplicate input by provider and provider ID, resolve conflicts for both places and translations, and return a complete identity map keyed by that pair. Remove the fallback read only once this contract holds.

**Pass:** synchronized searches with overlapping new places, existing places missing a translation and two providers sharing an external ID all return stable internal IDs. No lost translations or order-dependent mapping.

### 13 · Keep distinct nearby attractions — M · after 01 · Probe + choice

[Merge logic](../service/src/service/logic/places/places_service.py#L177) treats distance alone as identity. Two synthetic Google attractions with different IDs and names about 11 metres apart yielded only one at the default 50 m threshold. This may be deliberate density control, but it silently removes a destination.

Use provider identity first; require additional evidence such as a matching normalized name or known alias for cross-provider duplicates. Represent genuine co-located places separately. If the display needs less clutter, group rather than discard.

**Pass:** retain two distinct venues at one address, deduplicate the same provider ID and preserve the existing cross-language cathedral example in [provider tests](../service/tests/logic/test_places_service.py#L222). Review a small annotated dense-city sample before changing thresholds.

**Checkpoint D:** repeat nearby → guide → history from two clients. Verify independent translation rows, distinct destinations and correct recency.

## P2 — Improve speed, recovery and cost using evidence

### 14 · Establish a repeatable workload — M · after 01 · Measure

Add an offline performance fixture under `service/tests/` with controllable search, stream and synthesis latency, plus client timing around [selection](../client/src/pages/HomePage/HomePage.tsx#L130). Run cold and warm paths at 1, 10 and 25 concurrent selections, both repeated and distinct places. Record fixture sizes, versions, repetitions and warmup. These are test inputs, not estimates of traffic.

**Pass:** collect p50/p95 time to nearby results, first readable text, complete guide and playable audio; DB checkout wait and peak connections; requests and bytes by provider; failures, cancellations, cache hits and duplicate work. Keep deterministic correctness checks in CI and noisy timing comparisons outside merge gates.

### 15 · Release database resources during generation — M per step · after 05, 14 · Source + measure

The [request factory](../service/src/service/utils/init_db.py#L136) omits pool settings applied by the other factory. The [request DAL](../service/src/service/db/service_dal.py#L26) is captured by the [stream and background closure](../service/src/service/routers/gen_ai.py#L193). Session lifetime alone does not prove continuous connection use.

1. Consolidate engine construction while preserving event-loop ownership and shutdown disposal. Set the per-process budget from database capacity, replica count and worker count; do not simply raise the pool limits.
2. Read immutable inputs in short transactions. End those transactions before model or speech waits. Persist results and history in separate short scopes; background work must not rely on a request-owned session.

**Pass:** suspend fake generation after the initial reads. Checkouts return to baseline during the wait and an unrelated DB-backed request completes with a small pool. Verify cancellation, provider error, retry, and shutdown.

### 16 · Stop reading audio to answer a boolean — M · after 04, 14 · Probe

[Readiness and submission](../service/src/service/routers/gen_ai.py#L230) load a translation and [a full result row](../service/src/service/db/gwn_ai_dal.py#L57). Inspection of the generated query confirmed that its projection includes `guide_speech`. The `IS NOT NULL` predicate already filters out missing audio; bytes are fetched on hits, not every pending poll.

Use an existence/status query for readiness and cache checks, preserving not-found behavior without translation creation. Read only the summary on text hits. Reserve the binary fetch for the audio endpoint.

**Pass:** with a large synthetic MP3, status and text queries return no audio bytes and trigger no provider calls. Download still returns the original bytes. Compare bytes and query counts to 14.

### 17 · Prevent duplicate paid work — M per step · after 05, 08, 09, 14 · Race + measure

Two [submissions](../service/src/service/routers/gen_ai.py#L233) can both see no completed speech and schedule work. Measure duplicates per place/language/artifact, including the effect of on-demand speech. For concurrent demand, claim one generation atomically with expiry and a bounded retry path. Keep text and audio independent. Publish pending, ready and failed states compatibly with the existing `ready` field. Avoid holding a database lock across a provider call.

**Pass:** a burst of identical speech requests starts one synthesis; different languages proceed separately. A failed or interrupted owner can be retried, and a stale result cannot overwrite a newer one. Introduce an external queue only if durability or measured throughput warrants it.

**Checkpoint E:** rerun 14 with the same inputs. Report before/after timings, pool waits, provider calls, cost proxies and failure rates. Do not claim a speedup based on code structure alone.

### 18 · Recover after provider failures — M · after 01 · Probe

[`NominatimService`](../service/src/service/logic/places/nominatim_service.py#L85) converts a transient failure to a cacheable `None`. A fake timeout followed by success produced `None, None` with **one** upstream call. [Wikimedia](../service/src/service/logic/places/wikimedia_service.py#L303) similarly caches empty responses; the defaults are seven days for a surviving cache entry. [OSM filtering](../service/src/service/logic/places/overpass_service.py#L148) drops venues without thumbnails.

Distinguish provider failure, genuine absence and success before caching. Keep request coalescing, respect rate-limit backoff, use short negative caching only for confirmed misses. Reuse the [shared session](../service/src/service/logic/places/sessions.py) in `get_page_content` and reuse the Wikimedia service in the guide tool so per-instance cache keys can match.

**Pass:** a recovered provider is retried after backoff, confirmed misses expire sooner than successes, repeated successes reuse the cache, and closing the app releases provider sessions.

### 19 · Make search resilient without excessive fan-out — M per step · after 14, 18 · Source + measure

[Address lookup](../service/src/service/logic/places/places_service.py#L55) blocks both independent searches. Its failure prevents either search; provider failures can instead look like a valid empty result. [Overpass](../service/src/service/logic/places/overpass_service.py#L56) enriches returned elements concurrently, already capped by the upstream query.

Run address lookup alongside search if the additional calls on failure are acceptable. Allow a missing address; distinguish no matches from all enabled providers failing. Bound enrichment per provider across concurrent searches and retain successful venues on partial failure.

**Pass:** fake a slow address, failed address, one provider down, all providers down, and a valid empty result. Verify the correct UI for each and measure peak simultaneous calls, latency and provider volume before adopting limits.

### 20 · Give nearby caching one owner — M · after 10, 14, 19 · Source + choice

[Home always passes a radius](../client/src/pages/HomePage/HomePage.tsx#L104), while [both cache branches](../client/src/hooks/usePlaces.ts#L51) require it to be absent. The [old cache](../client/src/utils/placesCache.ts#L3) only considers elapsed time and distance. [PWA configuration](../client/vite.config.ts#L74) separately targets API hosts.

Prefer short-lived in-memory reuse keyed by radius, effective language and location tolerance, with explicit refresh. Reset on user change and do not store failures as empty results. Decide whether offline place data is a feature before restoring persistent storage. Keep live readiness out of stale fallback rules.

**Pass:** a repeat search with identical inputs avoids a second nearby call. Movement, radius, language, expiry or explicit refresh forces a new one. Test service-worker behavior in a built client, including an offline status check.

**Checkpoint F:** rerun the search workload with failures and a warm cache. Check recovery, duplicate network requests and the accuracy of visible results.

## P3 — Usability and maintenance

### 21 · Localize error recovery — M · after 03 · Source

[`home.invalidPlaceId`](../client/src/pages/HomePage/HomePage.tsx#L49) is missing in both locales. [Geolocation errors](../client/src/hooks/useGeolocation.ts#L159) are English strings; Home labels even API failures as location problems. Pass typed reasons to localized UI rather than provider text. Offer retry where useful.

**Pass:** invalid link, permission denial, unavailable location, timeout and search outage show the right title and action in English and Hebrew, with no raw keys. Check RTL and locale key parity.

### 22 · Make the mobile guide accessible — M · after 07, 09 · Choice

[Home](../client/src/pages/HomePage/HomePage.tsx#L260) hides the menu while results are open; [PlaceCard](../client/src/components/PlaceCard/PlaceCard.tsx#L60) enables delayed reveal unconditionally. Respect reduced motion, preserve visible focus and provide a clear route back to controls. Decide whether language changes should be possible without dismissing results.

**Pass:** keyboard-only selection, reading, playback, back and retry work with visible focus. Reduced motion reveals text immediately. Verify small screens, Hebrew layout and focus restoration after closing the sheet.

### 23 · Keep contracts and deployment checks independent — M per side · after 02, 03, 06 · Source

Preserve [client](../.github/workflows/client-ci.yml#L3) and [service](../.github/workflows/service-ci.yml#L3) path filters. Add real-shaped single-place and split-stream fixtures to client tests. On the service side validate matching serialized examples and run a migration-backed container health check. Use a common versioned contract sample or reproducible export; check each side against it without invoking the other stack on unrelated commits.

**Pass:** backend-only changes do not start frontend CI and vice versa. A shared contract change checks both consumers. A field rename, ignored stream finish reason or startup migration failure is caught without cloud credentials. Keep publishing/deployment disabled.

### 24 · Remove duplication only after coverage — S per change · after 08, 09, 23 · Source

Consolidate duplicate reset/selection paths in [HomePage](../client/src/pages/HomePage/HomePage.tsx#L108). Verify the exported `useSpeech` and `AudioBar` have no intended consumers before removing or consolidating them with actual playback. Rename `db/gwn_ai_dal.py` separately once import and patch targets are covered. Retire temporary dependency workarounds only when a regression test passes without each one.

**Pass:** one owner per selection/playback lifecycle, no orphan imports or stale test mocks, unchanged user journeys and no unrelated dependency churn.

## Execution and release decisions

- **Parallel work:** start 01 and 03 together. After 01, separate service work on 02/04/11/13/14/18 from client work on 09/21. Coordinate changes sharing `HomePage`, `PlaceCard` or the guide DAL. Sequence all migrations on one head. The numbered checkpoints are acceptance gates, not estimates.
- **Validation:** from `client/` run `yarn lint`, `yarn test:run`, `yarn build`. From `service/` run `uv run --no-sync cli lint` and, only after 01 with a disposable target, `uv run --no-sync pytest`. Run `prime lint full` before code commits. Run focused regression cases first, then the affected full suite. Record fixture versions and before/after results with the change.
- **Rollout:** preserve old response formats until installed clients have moved. Prefer additive migrations. Rehearse rollback using a disposable copy, compare artifact counts, and keep the prior reader compatible; never reverse a deduplication by discarding the surviving guide. A new database still needs the migration-backed check.
- **Product decisions:** default to on-demand audio, keep distinct co-located venues, prefer fresh nearby results over offline retention, and show results without a street label if geocoding fails. Confirm these defaults before implementing the corresponding tasks.
- **Defer:** a frontend rewrite, new state framework, distributed cache, spatial indexing, permanent worker fleet or cloud redesign. Revisit only with measured pressure, a concrete offline requirement or a durability target.
