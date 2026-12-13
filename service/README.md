# Guide Me Service

An AI-powered tourist guide backend that helps users discover and learn about points of interest near their location. Walk to any spot, and the service tells you what's nearby, generates rich descriptions, and produces audio narrations like a personal tour guide.

## What It Does

- **Nearby Place Discovery** -- Finds tourist-relevant places (museums, parks, landmarks, historical sites) within a configurable radius by merging results from Google Maps and OpenStreetMap, with smart cross-provider deduplication.
- **Reverse Geocoding** -- Converts GPS coordinates into human-readable addresses.
- **AI-Generated Guides** -- Streams rich Markdown travel descriptions for any place using an LLM agent enriched with Wikipedia knowledge.
- **Audio Guides** -- Generates spoken narrations via text-to-speech, optimized for on-location listening.
- **Multi-Language Support** -- All content (place names, addresses, AI descriptions, speech) respects the user's preferred language.
- **User Authentication** -- Google OAuth 2.0 login with JWT access tokens and secure refresh token rotation.
- **Place History** -- Tracks which places each user has visited.

## Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI |
| Python | 3.15+ |
| ORM / DB Models | SQLModel + SQLAlchemy 2.1 (async) |
| Database | PostgreSQL (asyncpg) |
| Migrations | Alembic |
| AI / LLM | Pydantic AI agent with Azure OpenAI |
| Speech Synthesis | Azure Cognitive Services Speech SDK |
| Geo APIs | Google Maps, Overpass (OSM), Nominatim |
| Knowledge Enrichment | Wikipedia, Wikimedia Commons, Wikidata |
| Auth | Google OAuth 2.0, PyJWT, bcrypt |
| Observability | Pydantic Logfire |
| Package Management | uv |

## API Endpoints

| Route | Description |
|---|---|
| `GET /health` | Health check |
| `GET /auth/login` | Initiate Google OAuth login |
| `POST /auth/refresh` | Refresh access token |
| `POST /auth/logout` | Logout |
| `GET /location/street` | Reverse geocode coordinates to address |
| `GET /location/nearby` | Find nearby points of interest |
| `POST /gen-ai/place/{id}/details` | Stream AI-generated guide for a place |
| `POST /gen-ai/place/{id}/speech` | Generate audio guide |
| `GET /gen-ai/place/{id}/speech` | Download audio guide |
| `GET /places` | User's place visit history |
| `GET /users/get-user-info` | Current user profile |
| `PUT /users/update-preferred-language` | Update preferred language |

## Architecture

```
src/service/
├── main.py              # FastAPI application and lifespan
├── config.py            # Configuration management
├── routers/             # API layer (health, auth, location, gen_ai, places, users)
├── logic/
│   ├── places/          # Place discovery, geocoding, deduplication, OSM + Google providers
│   ├── genai/           # LLM agent, guide generation, speech synthesis, prompt templates
│   └── auth/            # OAuth, JWT handling, refresh token rotation
├── middleware/           # Auth, exception handling, rate limiting
├── models/              # Pydantic request/response models
├── db/                  # Data access layer and SQLModel table definitions
├── utils/               # Logger, DB init, language mapping, async cache
└── alembic/             # Database migrations
```

Follows a layered pattern: **Routers** (API) → **Logic** (business rules) → **DB/DAL** (data access), with middleware handling cross-cutting concerns.
