import json
from pathlib import Path

import logfire
import pytest
from aioresponses import aioresponses
from dotenv import load_dotenv

TEST_ENV_FILE = Path(__file__).parent / "test.env"
if TEST_ENV_FILE.exists():
    load_dotenv(TEST_ENV_FILE)

from service.logic import GoogleMapsService  # noqa: E402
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
