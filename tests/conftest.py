import json
from pathlib import Path

import pytest
from aioresponses import aioresponses

from service.logic import GoogleMapsService
from service.models.location import Coordinates

# Test data directory
RESOURCES_DIR = Path(__file__).parent / "resources"


@pytest.fixture
def places_result_data() -> dict:
    """Load the places search result from JSON file."""
    with open(RESOURCES_DIR / "places_result.json") as f:
        return json.load(f)


@pytest.fixture
def address_result_data() -> dict:
    """Load the geocoding/address result from JSON file."""
    with open(RESOURCES_DIR / "address_result.json") as f:
        return json.load(f)


@pytest.fixture
def mock_aiohttp(places_result_data: dict, address_result_data: dict):
    """
    Mock all aiohttp HTTP requests to Google APIs.
    
    This fixture intercepts HTTP calls before they're sent, maximizing code coverage
    by testing all the logic up to the HTTP layer.
    """
    with aioresponses() as m:
        # Mock the Places API searchNearby endpoint
        m.post(
            "https://places.googleapis.com/v1/places:searchNearby",
            payload=places_result_data,
            status=200,
            repeat=True,
        )
        
        # Mock the Geocoding API reverse geocoding endpoint
        # This needs to match any query parameters
        m.get(
            "https://maps.googleapis.com/maps/api/geocode/json",
            payload=address_result_data,
            status=200,
            repeat=True,
        )
        
        # Mock the Places API get place details endpoint
        # Using regex pattern to match any place ID
        m.get(
            "https://places.googleapis.com/v1/places/ChIJ9wQBJOQHbUcRoW8D2tDapRw",
            payload={
                "id": "ChIJ9wQBJOQHbUcRoW8D2tDapRw",
                "displayName": {"text": "Stephansdom"},
                "photos": []
            },
            status=200,
            repeat=True,
        )
        
        yield m


@pytest.fixture
def test_coordinates() -> Coordinates:
    """Sample coordinates for testing (Vienna, Austria - Stephansplatz)."""
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def vienna_coordinates() -> Coordinates:
    """Vienna coordinates from the test data."""
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def google_maps_service(mock_aiohttp):
    """
    Google Maps Service with mocked HTTP responses.
    
    All HTTP calls to Google APIs are intercepted and mocked at the aiohttp level,
    ensuring maximum code coverage without making real API calls.
    """
    return GoogleMapsService()

