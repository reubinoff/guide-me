# Client — React, TypeScript and Vite

Read the [repo guide](../AGENTS.md) first. Run commands from `client/`.
Use Node 26 (`.nvmrc`) and Yarn Classic with `yarn.lock`.

```sh
yarn install --frozen-lockfile
yarn dev
```

Development and test builds point at `http://localhost:8000` in
[`config.ts`](src/api/config.ts). Other builds fall back to the live API
unless `VITE_API_BASE_URL` was set at build time. Do not exercise a production
preview against live accounts. `VITE_USE_MOCK` is not a network isolation
guarantee; explicitly stub requests in tests. Keep secrets out of client builds.

## Follow the feature

- **Entry and sign-in:** `src/main.tsx` mounts the providers. `src/App.tsx`
  protects `/` and defines `/login` and `/callback`. `ProtectedRoute` saves
  the local path and query as `returnUrl`; `CallbackPage` consumes it once.
  Preserve `?placeId=` across login. Keep auth state and refresh coordination
  in `src/contexts/AuthContext.tsx`, not in page effects.
- **Discovery:** `src/pages/HomePage/HomePage.tsx` coordinates selection and
  the sheet. Follow `useGeolocation` → `usePlaces` → `src/api/placesApi.ts`
  and `src/utils/placesCache.ts`. `useRecentPlaces` handles history. Check
  [wire contracts](src/api/AGENTS.md) before changing data shapes.
- **Reading:** `src/hooks/usePlaceDetails.ts` owns requests and stream state.
  Separate pending, completed, failed and cancelled work. A partial response
  must not suppress a retry. Check the request identity before applying updates
  or clearing state in cleanup; a newer request can use the same place ID.
- **Listening:** `src/components/PlaceCard/PlaceCard.tsx` drives the server
  narration flow. Trace its handlers before editing the separate `useSpeech`
  hook. Prevent double starts. On close, selection or language change and
  unmount, stop polling and playback, dispose of object URLs and ignore late
  downloads. Keep waits bounded and errors retryable.

## Language, cache and UI

- Add user-facing text, including accessible names and failures, to both
  [English](src/i18n/locales/en.json) and [Hebrew](src/i18n/locales/he.json).
  Keep interpolation names aligned. `useLanguage` sets `lang` and `dir`,
  changes the UI optimistically, then signals save success or failure.
- Browser locale is not necessarily the user's preference. `usePlaces`
  currently keys by `navigator.language` and invalidates on
  `guide-me:language-changed`. Test a saved preference different from the
  browser locale. Check both memory and local storage for invalidation,
  radius, distance and expiry. Storage failure must not block a fresh search.
- Keep component styles in adjacent `*.module.css` files; shared defaults
  belong in `src/index.css`. Follow adjacent folder exports and type-only
  imports. Use logical spacing, semantic controls, visible focus and reduced
  motion. Check narrow layouts, Hebrew direction and long place names.
- Distinguish denied location, no results, service failure and invalid links.
  Make recovery reachable by keyboard. Check focus when a sheet opens and
  returns to the invoking control, including the no-trigger shared-link case.

## Verify

```sh
yarn test:run src/hooks/usePlaceDetails.test.ts
yarn lint
yarn test:run
yarn build
```

Replace the first path with the affected `*.test.ts(x)` file. Keep tests next
to the unit; multi-page flows live in `src/__tests__/integration/`. See
`src/test/setup.ts` for global mocks and `src/test/utils.tsx` for render/user
helpers. Add required router or auth providers explicitly. Restore timers,
storage, locale and mocks. Exercise effect cleanup under remounts.

For selection changes, exercise grid, history and a direct link. Assert text
starts before Listen, then simulate a late response after switching places.
For UI work say which device sizes, languages and interactions were actually
checked. `yarn build` runs sitemap generation, TypeScript and Vite; review
`public/sitemap.xml` for incidental changes. Edit the generator under `scripts/`
for sitemap behavior, not the generated output alone.
