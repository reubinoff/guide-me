import json
from pathlib import Path
from unittest.mock import MagicMock

import logfire
import pytest
from aioresponses import aioresponses
from dotenv import load_dotenv

TEST_ENV_FILE = Path(__file__).parent / "test.env"
if TEST_ENV_FILE.exists():
    load_dotenv(TEST_ENV_FILE)

from service.logic import GoogleMapsService  # noqa: E402
from service.logic.genai.models import PlaceDetailsAiResponse  # noqa: E402
from service.models.location import Coordinates  # noqa: E402

# Test data directory
RESOURCES_DIR = Path(__file__).parent / "resources"

# Load test environment variables


logfire.configure(send_to_logfire=False, service_name="tests")


@pytest.fixture
def places_result_data() -> dict:
    with open(RESOURCES_DIR / "places_result.json") as f:
        return json.load(f)


@pytest.fixture
def address_result_data() -> dict:
    with open(RESOURCES_DIR / "address_result.json") as f:
        return json.load(f)


@pytest.fixture
def mock_aiohttp(places_result_data: dict, address_result_data: dict):
    import re

    with aioresponses() as m:
        # Mock the Places API searchNearby endpoint
        m.post(
            "https://places.googleapis.com/v1/places:searchNearby",
            payload=places_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Geocoding API reverse geocoding endpoint
        # Use regex pattern to match URL with any query parameters
        m.get(
            re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
            payload=address_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Places API get place details endpoint
        # Using regex pattern to match any place ID
        m.get(
            re.compile(r"https://places\.googleapis\.com/v1/places/[^/]+$"),
            payload={
                "id": "ChIJ9wQBJOQHbUcRoW8D2tDapRw",
                "displayName": {"text": "Stephansdom"},
                "photos": [],
            },
            status=200,
            repeat=True,
        )

        yield m


@pytest.fixture
def test_coordinates() -> Coordinates:
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def vienna_coordinates() -> Coordinates:
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def google_maps_service(mock_aiohttp):
    return GoogleMapsService()


# GenAI Agent Fixtures


@pytest.fixture
def sample_ai_response() -> PlaceDetailsAiResponse:
    """Create sample AI response for testing."""
    return PlaceDetailsAiResponse(
        summary="St. Stephen's Cathedral is a stunning Gothic masterpiece and Vienna's most important religious building.",
        highlights=[
            "Iconic Gothic architecture with colorful tile roof",
            "Climb the South Tower for panoramic city views",
            "Explore the catacombs beneath the cathedral",
            "Marvel at the intricate stone carvings and stained glass",
        ],
        guide="",
        guide_duration_minutes=45,
    )


@pytest.fixture
def mock_agent_result(sample_ai_response: PlaceDetailsAiResponse) -> MagicMock:
    """Create mock agent result with sample AI response."""
    mock_result = MagicMock()
    mock_result.output = sample_ai_response
    return mock_result


# Auth/OAuth Fixtures


def create_mock_google_id_token(email: str = "test@example.com", name: str = "Test User") -> str:
    """Create a mock Google ID token for testing."""
    import base64

    payload = {
        "iss": "https://accounts.google.com",
        "sub": "123456789",
        "aud": "test-client-id.apps.googleusercontent.com",
        "email": email,
        "email_verified": True,
        "name": name,
        "picture": "https://example.com/photo.jpg",
    }
    # Create a simple base64 encoded token (not a real JWT, just for testing decode without verification)
    header = base64.urlsafe_b64encode(json.dumps({"alg": "RS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    signature = base64.urlsafe_b64encode(b"fake_signature").decode().rstrip("=")
    return f"{header}.{body}.{signature}"


@pytest.fixture
def mock_google_oauth():
    """Mock Google OAuth endpoints for testing authentication."""
    mock_id_token = create_mock_google_id_token()

    with aioresponses() as m:
        # Mock Google token exchange endpoint
        m.post(
            "https://oauth2.googleapis.com/token",
            payload={
                "access_token": "mock_access_token",
                "expires_in": 3600,
                "token_type": "Bearer",
                "scope": "openid email profile",
                "id_token": mock_id_token,
                "refresh_token": "mock_refresh_token",
            },
            status=200,
            repeat=True,
        )

        yield m
