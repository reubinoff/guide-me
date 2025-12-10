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


@pytest.mark.asyncio
async def test_reverse_geocode_address_parsing(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test that address is properly parsed from geocoding results."""
    result = await google_maps_service.reverse_geocode(test_coordinates)

    # Verify address components
    address = result.address
    assert address.formatted_address == "Stephansplatz 3, 1010 Wien, Austria"
    assert address.street_number == "3"
    assert address.street_name == "Stephansplatz"
    assert address.city == "Wien"
    assert address.state == "Wien"
    assert address.country == "Austria"
    assert address.postal_code == "1010"


@pytest.mark.asyncio
async def test_find_nearby_places_filters_by_rating(
    google_maps_service: GoogleMapsService, test_coordinates: Coordinates
):
    """Test that places are filtered by minimum rating and user count."""
    result = await google_maps_service.find_nearby_places(test_coordinates)

    # All returned places should meet minimum requirements
    for place in result.places:
        assert place.rating is not None
        assert place.user_ratings_total is not None
        # The mock data should already be filtered by the service
        assert place.rating >= google_maps_service.cfg.min_rating
        assert place.user_ratings_total >= google_maps_service.cfg.min_user_ratings_total


@pytest.mark.asyncio
async def test_find_nearby_places_sorted_by_distance(
    google_maps_service: GoogleMapsService, test_coordinates: Coordinates
):
    """Test that places are sorted by distance from query location."""
    result = await google_maps_service.find_nearby_places(test_coordinates)

    # Verify places are sorted by distance
    distances = [place.distance_meters for place in result.places]
    assert distances == sorted(distances), "Places should be sorted by distance"


@pytest.mark.asyncio
async def test_find_nearby_places_includes_photo_urls(
    google_maps_service: GoogleMapsService, test_coordinates: Coordinates
):
    """Test that places include photo URLs when available."""
    result = await google_maps_service.find_nearby_places(test_coordinates)

    # At least some places should have photos
    places_with_photos = [p for p in result.places if p.thumbnail_url is not None]
    assert len(places_with_photos) > 0, "Some places should have thumbnail URLs"

    # Verify photo URL format
    for place in places_with_photos:
        assert "places.googleapis.com" in place.thumbnail_url
        assert "media" in place.thumbnail_url
        assert "maxWidthPx=400" in place.thumbnail_url


@pytest.mark.asyncio
async def test_find_nearby_places_deduplicates(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test that duplicate places are removed from results."""
    result = await google_maps_service.find_nearby_places(test_coordinates)

    # Verify no duplicate place IDs
    place_ids = [place.place_id for place in result.places]
    assert len(place_ids) == len(set(place_ids)), "No duplicate place IDs should exist"


@pytest.mark.asyncio
async def test_places_client_search_nearby(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test the PlacesClient search_nearby method directly."""
    result = await google_maps_service.places_client.search_nearby(
        coordinates=test_coordinates,
        radius=1000,
        included_types=["restaurant"],
        excluded_types=set(),
        max_results=20,
    )

    assert "places" in result
    assert len(result["places"]) > 0

    # Verify place data structure
    first_place = result["places"][0]
    assert "id" in first_place
    assert "displayName" in first_place
    assert "location" in first_place
    assert "rating" in first_place


@pytest.mark.asyncio
async def test_places_client_reverse_geocode(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test the PlacesClient reverse_geocode method directly."""
    result = await google_maps_service.places_client.reverse_geocode(test_coordinates)

    assert result.get("status") == "OK"
    assert "results" in result
    assert len(result["results"]) > 0

    # Verify result structure
    first_result = result["results"][0]
    assert "formatted_address" in first_result
    assert "address_components" in first_result
    assert "place_id" in first_result


@pytest.mark.asyncio
async def test_get_photo_url_format(google_maps_service: GoogleMapsService):
    """Test photo URL generation."""
    photo_name = "places/ChIJ9wQBJOQHbUcRoW8D2tDapRw/photos/test123"

    # Test with only max width
    url = google_maps_service.places_client.get_photo_url(photo_name, max_width=400)
    assert photo_name in url
    assert "maxWidthPx=400" in url
    assert "key=" in url

    # Test with both width and height
    url_with_height = google_maps_service.places_client.get_photo_url(photo_name, max_width=400, max_height=300)
    assert "maxWidthPx=400" in url_with_height
    assert "maxHeightPx=300" in url_with_height


@pytest.mark.asyncio
async def test_search_nearby_with_language_code(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test that language_code parameter is accepted and passed through."""
    result = await google_maps_service.places_client.search_nearby(
        coordinates=test_coordinates,
        radius=1000,
        included_types=["restaurant"],
        excluded_types=set(),
        max_results=20,
        language_code="es",
    )

    assert "places" in result
    assert len(result["places"]) > 0


@pytest.mark.asyncio
async def test_find_nearby_places_with_language(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test that language parameter works end-to-end in find_nearby_places."""
    result = await google_maps_service.find_nearby_places(test_coordinates, language_code="fr")

    assert result is not None
    assert result.query_location == test_coordinates
    assert result.query_address is not None
    assert len(result.places) > 0


@pytest.mark.asyncio
async def test_reverse_geocode_with_language(google_maps_service: GoogleMapsService, test_coordinates: Coordinates):
    """Test that language parameter works for reverse geocoding."""
    result = await google_maps_service.reverse_geocode(test_coordinates, language_code="de")

    assert result is not None
    assert result.coordinates == test_coordinates
    assert result.address is not None
    assert result.address.formatted_address is not None
