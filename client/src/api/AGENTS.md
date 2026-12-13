# Browser API boundary

Follow the [client guide](../../AGENTS.md). Use `config.ts` for the base URL,
`authApi.ts` for sign-in/session requests and `placesApi.ts` for place data.
Keep wire types and conversions here or in `../types/`; do not cast a wire
response to a UI model just because both have a `place_id`.

## Check the shape at each endpoint

- `GET /location/nearby` returns the discovery shape. A UI `Place` has a
  numeric `id` and a provider-specific string `place_id`.
- `GET /places/{place_id}` returns `SinglePlaceResponse`. In `getPlaceById`,
  map wire `place_id: 123` to UI `id: 123` and wire `provider_id: "abc"` to
  UI `place_id: "abc"`. Sharing again must produce `/?placeId=123`.
- `GET /places` returns history (`RecentPlace`), with `place_name` and flat
  coordinates. Check the history selection adapter, not just the single-place
  response. See the [router](../../../service/src/service/routers/places.py).
- Send cookies using the existing request helpers. `COOKIE_AUTH_PLACEHOLDER`
  marks cookie auth and must never be sent as a bearer credential. Preserve
  abort signals and auth handling when wrapping fetch. Keep server error text
  separate from localized UI copy.

## Guide wire contract

All paths below are relative to `/gen-ai/place/{internal_id}`.

- `POST /details` requests `Accept: application/x-ndjson`. The browser parser
  expects framed data. The [service](../../../service/src/service/routers/gen_ai.py)
  still serves `text/plain` to legacy callers without that negotiation.
- Each UTF-8 line is an event. A `snapshot` **replaces** the Markdown so far.
  A `complete` supplies the final text or confirms the latest snapshot.
  `error`, malformed data or EOF without `complete` must not mark a guide
  successful. A disconnected request may end without an error frame.
- A transport chunk need not be a full line or even a full character. Keep
  decoder state and the unfinished line, process multiple events per read,
  flush at EOF and release the reader on all exits. Do not parse Markdown
  newlines as frame boundaries.
- Only after Listen: `POST /speech` → `204` with **no JSON body**, then
  `GET /speech/ready` → `{"ready": true}` when available, then `GET /speech`
  → `audio/mpeg`. A 204 is not a readiness signal.

Run from `client/`: `yarn test:run src/api/`. Pair a protocol change with
[service tests](../../../service/tests/logic/test_stream_protocol.py) and
`streamFixtures.test.ts`. Include Hebrew split inside a character, joined
frames, no trailing newline, truncated output and a cached response.
For auth changes also run `yarn test:run src/__tests__/integration/auth-flow.test.tsx`.
