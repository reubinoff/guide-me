"""
Tests for Google Maps Places functionality.

All HTTP calls to Google APIs are mocked at the aiohttp level using the fixtures
defined in conftest.py, ensuring maximum code coverage without real API calls.
"""
import pytest

from service.logic import GoogleMapsService
from service.models.location import Coordinates


@pytest.mark.asyncio
async def test_reverse_geocode(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test reverse geocoding with mocked HTTP response."""
    result = await google_maps_service.reverse_geocode(test_coordinates)
    
    assert result is not None
    assert result.coordinates == test_coordinates
    assert result.address is not None
    assert result.address.formatted_address is not None
    assert result.place_id is not None


@pytest.mark.asyncio
async def test_find_nearby_places(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test finding nearby places with mocked HTTP responses."""
    result = await google_maps_service.find_nearby_places(test_coordinates)
    
    assert result is not None
    assert result.query_location == test_coordinates
    assert result.query_address is not None
    assert result.radius_meters > 0
    assert len(result.places) > 0
    assert result.total_found > 0
    
    # Verify first place has expected data
    first_place = result.places[0]
    assert first_place.place_id is not None
    assert first_place.name is not None
    assert first_place.coordinates is not None
    assert first_place.rating is not None
    assert first_place.user_ratings_total is not None

