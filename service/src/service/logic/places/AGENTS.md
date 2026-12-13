# Nearby discovery and provider adapters

Start with the [service guide](../../../../AGENTS.md). The
[location router](../../routers/location.py) resolves the language, validates
coordinates and radius in meters, invokes `PlacesService`, saves results and
maps provider identities to internal IDs. Keep HTTP details out of the merge.

## Trace a search

- `places_service.py` handles reverse geocoding, concurrent Google and
  Overpass searches, deduplication, ordering and the result limit. Keep
  `total_found` and `provider_stats` consistent with the returned list.
- `google_maps_service.py` and `overpass_service.py` normalize responses.
  `places_client.py` and `overpass_client.py` handle transport.
  `nominatim_service.py` and `wikimedia_service.py` provide enrichment.
  Keep provider-specific fields and language conversions in their adapter.
- `sessions.py` reuses HTTP sessions by event loop, provider and timeout.
  Do not close a shared session after each request or reuse one across loops.
  The app lifespan and tests call `close_sessions()`. Keep timeouts bounded
  and account for retries and per-result enrichment when changing fan-out.

## Cases that distinguish correct behavior

- **Partial failure:** a missing street label should not discard venues.
  Return useful results from a surviving provider. Distinguish a successful
  empty list from all providers failing (`PlacesSearchError`). Test the
  disabled Overpass branch separately: it currently returns an empty list,
  not an exception. Do not convert cancellation into a successful search.
- **Recovery:** check the next request after a timeout, rate limit or failed
  enrichment. Several methods use `alru_cache`; a caught failure returned
  as an ordinary empty value can be cached. Include language and relevant
  inputs in cache decisions. Do not retain a failed response as a good hit.
- **Matching:** distinguish physical proximity from venue identity. Exercise
  aliases, unrelated neighbors, same-name branches and non-Latin names.
  Check both Overpass's own name deduplication and the cross-provider merge.
  Keep quality selection separate from the decision that two venues match.
  Preserve the selected provider and ID together through [persistence](../../db/AGENTS.md).

Use mocked provider traffic after the [test preflight](../../../../tests/AGENTS.md).
Start in `tests/logic/` with `test_places_service_resilience.py`,
`test_place_name_matching.py`, `test_sessions.py` and the relevant adapter
tests. Check IDs and serialized results in `tests/routers/test_location.py`.
For cost changes count provider calls and retries on a repeated search.
