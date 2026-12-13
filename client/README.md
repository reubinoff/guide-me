# Guide Me Client

A mobile-first PWA that helps users discover nearby points of interest with AI-powered guides and audio narrations. Tap "Guide Me", and the app finds what's around you, streams rich AI-generated descriptions, and plays spoken tour guides -- like having a personal guide in your pocket.

## What It Does

- **Nearby Place Discovery** -- Detects the user's GPS location and presents a visual grid of nearby places with thumbnails, ratings, and distance indicators. Search radius is adjustable via a slider.
- **AI-Generated Insights** -- Streams real-time markdown descriptions for any selected place, rendered with a paragraph-by-paragraph typing animation.
- **Audio Narration** -- Generates and plays AI-spoken audio guides with a mini-player (play, pause, stop, progress bar, equalizer visualization).
- **Google OAuth Authentication** -- Sign in with Google using HTTP-only cookie-based auth with automatic token refresh.
- **Recent Places History** -- Accessible via sidebar, shows the last visited places.
- **Deep Linking** -- Share a link to a specific place; recipients see the place details directly.
- **Internationalization** -- Supports English and Hebrew with full RTL layout support.
- **PWA** -- Installable as a standalone app with offline-ready service worker.

## Tech Stack

| Category | Technology |
|---|---|
| Framework | React 19 + TypeScript 5.9 |
| Build | Vite 7.3 (SWC) |
| Styling | Tailwind CSS 4.2 + CSS Modules |
| Routing | React Router DOM 7 |
| Animations | Framer Motion 12 |
| Markdown | react-markdown |
| i18n | i18next + react-i18next |
| PWA | vite-plugin-pwa (Workbox) |
| Testing | Vitest + Testing Library |
| Package Manager | Yarn |

## Screens

| Route | Description |
|---|---|
| `/` | Main discovery screen -- "Guide Me" button, radius slider, places grid, bottom sheet with place details, sidebar menu |
| `/login` | Google OAuth sign-in with animated card |
| `/callback` | OAuth callback handler, redirects to home on success |

## Architecture

```
src/
├── main.tsx                # Entry point (React root, BrowserRouter, AuthProvider)
├── App.tsx                 # Route definitions, RTL/LTR direction
├── api/                    # Backend API layer (auth, places, streaming, speech)
├── types/                  # TypeScript interfaces (places, auth)
├── contexts/               # React context providers (auth state, token refresh)
├── hooks/                  # Custom hooks (geolocation, places, AI details, speech, language, typing effect)
├── pages/                  # Page components (Home, Login, Callback)
├── components/             # Reusable UI (GuideButton, BottomSheet, PlacesGrid, PlaceCard, AudioBar, MenuSidebar, etc.)
├── i18n/                   # i18next config and locale files (en, he)
├── utils/                  # Utilities (places cache)
└── assets/                 # Static assets (icons, images)
```
