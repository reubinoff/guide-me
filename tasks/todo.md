# Guide Me — implementation checklist

[Review, code references, dependencies and acceptance criteria](plan.md) · Baseline `c49c5ed` · No changes implemented yet.

Each checkbox is an outcome. Keep the regression test in the same change. Split tasks marked “per side” or “per step” in the plan into separately reviewable changes.

## Start now

- [ ] 01 **Service · P0** — Prove the test runner refuses a non-disposable target before any destructive action.
- [ ] 03 **Client · P1** — Open, read and reshare place 123 using the correct internal and provider IDs.
- [ ] 04 **Service · P1** — Generate written details for speech-only and incomplete rows. Requires 01.
- [ ] 02 **Service · P1** — Migrate both new and existing databases; accept users without pictures. Requires 01.

**A:** Confirm a shared place with cached speech opens with a nonempty written guide.

## Finish one guide correctly

- [ ] 05 **Service** — Reconcile duplicate artifacts and make concurrent writes lossless. Requires 02, 04.
- [ ] 06 **Both** — Test framed snapshots with arbitrary byte boundaries and explicit completion. Requires 04.
- [ ] 07 **Client** — Retry cancelled/failed requests and ignore stale completions. Requires 06.

**B:** Match final Markdown across fresh, cached and retried requests, including Hebrew.

- [ ] 09 **Client** — Stop polling on timeout/close and prevent late or duplicate playback. Requires 03.
- [ ] 08 **Client** — Start text independently of speech from all three selection paths. Requires 03, 05, 07; coordinate with 09.
- [ ] 10 **Both** — Apply the saved language on the very next request and across sign-ins. Requires 01, 07.

**C:** Check slow/failed narration, changing language and leaving mid-download.

## Protect discovery and history

- [ ] 11 **Service** — Deduplicate visits before limiting recent results. Requires 01.
- [ ] 12 **Service** — Return consistent place IDs under simultaneous searches. Requires 02.
- [ ] 13 **Service** — Keep distinct nearby destinations and deduplicate true aliases. Requires 01 and a product rule.

**D:** Repeat a search from two clients with overlapping places, translations and repeated visits.

## Measure performance and cost

- [ ] 14 **Both** — Record a repeatable cold/warm workload baseline. Requires 01; can start early.
- [ ] 15 **Service** — Apply one pool budget and free checkouts during slow generation. Requires 05, 14.
- [ ] 16 **Service** — Exclude MP3 data from readiness and text projections. Requires 04, 14.
- [ ] 17 **Service** — Coalesce repeated narration requests and recover failed work. Requires 05, 08, 09, 14.

**E:** Compare first text, playback, connection waits, provider calls, transferred bytes and failures on identical inputs.

- [ ] 18 **Service** — Recover after temporary provider errors and reuse HTTP sessions. Requires 01.
- [ ] 19 **Both** — Return useful partial results and distinguish outages from emptiness. Requires 14, 18.
- [ ] 20 **Client** — Reuse nearby results only for matching inputs and freshness. Requires 10, 14, 19.

**F:** Replay provider recovery and offline/online changes without stale status or repeated calls.

## Usability and ongoing quality

- [ ] 21 **Client** — Localize invalid-link, location and search failure states. Requires 03.
- [ ] 22 **Client** — Verify reduced motion, focus, mobile controls and RTL. Requires 07, 09.
- [ ] 23 **Both** — Catch wire-format and migration drift while preserving path-scoped CI. Requires 02, 03, 06.
- [ ] 24 **Both** — Consolidate only demonstrably redundant code after regression coverage. Requires 08, 09, 23.

**Final check:** affected lint, type checks, tests and builds pass; backend-only changes do not trigger client CI. Confirm release and rollback decisions in the plan. No cloud deployment is part of this checklist.
