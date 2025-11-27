# Guide Me

A location-based service that helps you discover points of interest near any coordinates.

## Features

- 🗺️ Reverse geocoding (coordinates → address)
- 📍 Find nearby points of interest (museums, parks, landmarks, etc.)
- 📏 Distance calculations from query point
- 🔍 Smart deduplication across categories
- 📊 Full observability with Logfire integration

## Setup

### 1. Install Dependencies

```bash
uv sync
```

### 2. Configure API Keys

**Recommended: Home Directory (Most Secure)**

```bash
mkdir -p ~/.config/guide-me
cp dev.env.example ~/.config/guide-me/secrets.env
# Edit the file and add your real API keys
vim ~/.config/guide-me/secrets.env
```

**Alternative: Project Directory (Quick Development)**

```bash
cp dev.env.example dev.env
# Edit the file and add your real API keys
vim dev.env
```

> ⚠️ **Note**: `dev.env` is gitignored and safe for local development, but storing secrets in `~/.config/guide-me/secrets.env` is more secure and recommended for production.

### 3. Get API Keys

- **Google Maps API Key**: Get from [Google Cloud Console](https://console.cloud.google.com/)
  - Enable: Geocoding API and Places API
- **Logfire Token**: Get from [Logfire](https://logfire.pydantic.dev/) (optional)

### 4. Run the Service

```bash
uv run uvicorn src.service.main:app --reload
```

## Configuration

The application looks for configuration in these locations (in order):
1. `dev.env` in project root
2. `~/.config/guide-me/secrets.env` in your home directory

Available configuration options:

| Variable | Description | Default |
|----------|-------------|---------|
| `GOOGLE_MAPS_API_KEY` | Google Maps API key | Required |
| `RADIUS_IN_METERS` | Search radius | 50 |
| `MAX_RESULTS_PER_LOCATION` | Max results to return | 10 |
| `LOGFIRE_TOKEN` | Logfire logging token | Optional |
| `LOG_LEVEL` | Logging level | INFO |
| `SERVICE_NAME` | Service name for logs | guide-me |

## Usage

### API Endpoint

Health check:
```bash
curl http://localhost:8000/health/
```

### Python SDK

```python
from src.service.services import GoogleMapsService
from src.service.models import Coordinates

# Initialize service
service = GoogleMapsService()

# Reverse geocode
coords = Coordinates(latitude=40.7128, longitude=-74.0060)
result = service.reverse_geocode(coords)
print(result.address.formatted_address)

# Find nearby places
nearby = service.find_nearby_places(coords)
for place in nearby.places:
    print(f"{place.name} - {place.distance_meters}m away")
```

## Development

### Project Structure

```
src/service/
├── main.py                    # FastAPI application
├── config.py                  # Configuration management
├── models/                    # Pydantic data models
│   └── location.py
├── services/                  # Business logic
│   └── google_maps_service.py
├── utils/                     # Utilities
│   └── logger.py
└── routers/                   # API endpoints
    └── health.py
```

## License

MIT

