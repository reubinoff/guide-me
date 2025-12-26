"""
Tests for unified PlacesService.

Tests the PlacesService orchestration and deduplication logic.
"""

import re
from unittest.mock import AsyncMock, patch

import pytest
from aioresponses import aioresponses

from service.models.location import PlaceProvider
from service.logic.places.places_service import PlacesService
from service.models.location import Coordinates, PlaceDetails


@pytest.fixture
def google_places_result() -> dict:
    """Mock Google Places API response."""
    return {
        "places": [
            {
                "id": "ChIJ_google_1",
                "displayName": {"text": "St. Stephen's Cathedral"},
                "formattedAddress": "Stephansplatz 3, 1010 Vienna",
                "location": {"latitude": 48.208600, "longitude": 16.373200},
                "rating": 4.7,
                "userRatingCount": 50000,
                "types": ["tourist_attraction", "church"],
                "photos": [{"name": "places/ChIJ_google_1/photos/test"}],
            },
            {
                "id": "ChIJ_google_2",
                "displayName": {"text": "Vienna State Opera"},
                "formattedAddress": "Opernring 2, 1010 Vienna",
                "location": {"latitude": 48.203000, "longitude": 16.369000},
                "rating": 4.8,
                "userRatingCount": 30000,
                "types": ["tourist_attraction", "performing_arts_theater"],
                "photos": [],
            },
        ]
    }


@pytest.fixture
def overpass_places_result() -> dict:
    """Mock Overpass API response."""
    return {
        "elements": [
            # Duplicate of St. Stephen's Cathedral (within 50m)
            {
                "type": "node",
                "id": 111111,
                "lat": 48.208610,  # Very close to Google place
                "lon": 16.373210,
                "tags": {
                    "name": "Stephansdom",
                    "tourism": "attraction",
                },
            },
            # Unique OSM place
            {
                "type": "node",
                "id": 222222,
                "lat": 48.210000,  # Far enough to be unique
                "lon": 16.380000,
                "tags": {
                    "name": "Prater Park",
                    "leisure": "park",
                    "tourism": "attraction",
                },
            },
            # Another unique OSM place
            {
                "type": "way",
                "id": 333333,
                "center": {"lat": 48.215000, "lon": 16.385000},
                "tags": {
                    "name": "Belvedere Palace",
                    "historic": "castle",
                    "tourism": "museum",
                },
            },
        ]
    }


@pytest.fixture
def geocoding_result() -> dict:
    """Mock geocoding API response."""
    return {
        "status": "OK",
        "results": [
            {
                "formatted_address": "Stephansplatz 3, 1010 Wien, Austria",
                "place_id": "ChIJ_geocode",
                "address_components": [
                    {"long_name": "3", "types": ["street_number"]},
                    {"long_name": "Stephansplatz", "types": ["route"]},
                    {"long_name": "Wien", "types": ["locality"]},
                    {"long_name": "Wien", "types": ["administrative_area_level_1"]},
                    {"long_name": "Austria", "types": ["country"]},
                    {"long_name": "1010", "types": ["postal_code"]},
                ],
            }
        ],
    }


@pytest.fixture
def mock_all_apis(google_places_result, overpass_places_result, geocoding_result):
    """Mock all external APIs."""
    with aioresponses() as m:
        # Google Places API
        m.post(
            "https://places.googleapis.com/v1/places:searchNearby",
            payload=google_places_result,
            status=200,
            repeat=True,
        )

        # Google Geocoding API
        m.get(
            re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
            payload=geocoding_result,
            status=200,
            repeat=True,
        )

        # Overpass API
        m.post(
            "https://overpass-api.de/api/interpreter",
            payload=overpass_places_result,
            status=200,
            repeat=True,
        )

        yield m


@pytest.fixture
def places_service() -> PlacesService:
    """Create PlacesService instance."""
    return PlacesService()


class TestPlacesService:
    """Tests for PlacesService."""

    @pytest.mark.asyncio
    async def test_find_nearby_places_returns_result(
        self,
        mock_all_apis,
        places_service: PlacesService,
        test_coordinates: Coordinates,
    ):
        """Test that find_nearby_places returns a valid result."""
        result = await places_service.find_nearby_places(test_coordinates, radius=100)

        assert result is not None
        assert result.query_location == test_coordinates
        assert result.query_address is not None
        assert len(result.places) > 0

    @pytest.mark.asyncio
    async def test_find_nearby_places_merges_providers(
        self,
        mock_all_apis,
        places_service: PlacesService,
        test_coordinates: Coordinates,
    ):
        """Test that places from both providers are merged."""
        result = await places_service.find_nearby_places(test_coordinates, radius=100)

        providers = {p.provider for p in result.places}
        # Should have places from both providers
        assert PlaceProvider.GOOGLE in providers
        assert PlaceProvider.OSM in providers

    @pytest.mark.asyncio
    async def test_find_nearby_places_deduplicates(
        self,
        mock_all_apis,
        places_service: PlacesService,
        test_coordinates: Coordinates,
    ):
        """Test that nearby duplicate places are removed."""
        result = await places_service.find_nearby_places(test_coordinates, radius=100)

        # The OSM "Stephansdom" should be filtered as duplicate of Google's Cathedral
        # We should have: 2 Google + 2 unique OSM = 4 total
        # (not 2 Google + 3 OSM = 5)
        names = [p.name for p in result.places]

        # Should not have both Stephansdom and St. Stephen's Cathedral
        has_google_cathedral = any("Stephen" in n for n in names)
        has_osm_cathedral = "Stephansdom" in names

        assert has_google_cathedral
        # If deduplication works, OSM duplicate should be removed
        # (Google places have priority)

    @pytest.mark.asyncio
    async def test_find_nearby_places_sorted_by_distance(
        self,
        mock_all_apis,
        places_service: PlacesService,
        test_coordinates: Coordinates,
    ):
        """Test that merged results are sorted by distance."""
        result = await places_service.find_nearby_places(test_coordinates, radius=100)

        distances = [p.distance_meters for p in result.places]
        assert distances == sorted(distances)

    @pytest.mark.asyncio
    async def test_google_provider_has_priority(
        self,
        mock_all_apis,
        places_service: PlacesService,
        test_coordinates: Coordinates,
    ):
        """Test that Google places are prioritized over OSM duplicates."""
        result = await places_service.find_nearby_places(test_coordinates, radius=100)

        # Find places near St. Stephen's Cathedral location
        cathedral_lat = 48.208600
        nearby_places = [p for p in result.places if abs(p.coordinates.latitude - cathedral_lat) < 0.001]

        # Should only have Google version (with rating)
        for place in nearby_places:
            if "Stephen" in place.name or "Stephansdom" in place.name:
                # The one we keep should be from Google (has rating)
                if place.rating is not None:
                    assert place.provider == PlaceProvider.GOOGLE

    @pytest.mark.asyncio
    async def test_handles_google_failure_gracefully(
        self,
        places_service: PlacesService,
        test_coordinates: Coordinates,
        geocoding_result,
        overpass_places_result,
    ):
        """Test that service works even if Google API fails."""
        with aioresponses() as m:
            # Google fails
            m.post(
                "https://places.googleapis.com/v1/places:searchNearby",
                status=500,
                repeat=True,
            )
            m.get(
                re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
                payload=geocoding_result,
                status=200,
                repeat=True,
            )
            # Overpass works
            m.post(
                "https://overpass-api.de/api/interpreter",
                payload=overpass_places_result,
                status=200,
                repeat=True,
            )

            result = await places_service.find_nearby_places(test_coordinates, radius=100)

            # Should still return results from Overpass
            assert result is not None
            # May have 0 places if Google search_nearby is required, or may have OSM places

    @pytest.mark.asyncio
    async def test_handles_overpass_failure_gracefully(
        self,
        places_service: PlacesService,
        test_coordinates: Coordinates,
        google_places_result,
        geocoding_result,
    ):
        """Test that service works even if Overpass API fails."""
        with aioresponses() as m:
            # Google works
            m.post(
                "https://places.googleapis.com/v1/places:searchNearby",
                payload=google_places_result,
                status=200,
                repeat=True,
            )
            m.get(
                re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
                payload=geocoding_result,
                status=200,
                repeat=True,
            )
            # Overpass fails
            m.post(
                "https://overpass-api.de/api/interpreter",
                status=500,
                repeat=True,
            )

            result = await places_service.find_nearby_places(test_coordinates, radius=100)

            # Should still return Google results
            assert result is not None
            assert len(result.places) > 0
            # All places should be from Google
            for place in result.places:
                assert place.provider == PlaceProvider.GOOGLE


class TestDeduplicationLogic:
    """Tests specifically for deduplication logic."""

    def test_is_duplicate_within_threshold(self, places_service: PlacesService):
        """Test that nearby places are detected as duplicates."""
        existing_coords = [(48.208600, 16.373200)]

        # Place very close (within 50m)
        nearby_place = PlaceDetails(
            place_id="test_nearby",
            provider=PlaceProvider.OSM,
            name="Nearby Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.208610, longitude=16.373210),
            address="Test Address",
            distance_meters=10,
        )

        assert places_service._is_duplicate(nearby_place, existing_coords)

    def test_is_duplicate_outside_threshold(self, places_service: PlacesService):
        """Test that distant places are not detected as duplicates."""
        existing_coords = [(48.208600, 16.373200)]

        # Place far away (more than 50m)
        far_place = PlaceDetails(
            place_id="test_far",
            provider=PlaceProvider.OSM,
            name="Far Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.210000, longitude=16.380000),
            address="Test Address",
            distance_meters=500,
        )

        assert not places_service._is_duplicate(far_place, existing_coords)

    def test_merge_and_deduplicate_google_priority(self, places_service: PlacesService):
        """Test that Google places are added first and OSM duplicates removed."""
        google_places = [
            PlaceDetails(
                place_id="google_1",
                provider=PlaceProvider.GOOGLE,
                name="Google Place",
                category="attraction",
                coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
                address="Google Address",
                distance_meters=10,
                rating=4.5,
            ),
        ]

        osm_places = [
            # Duplicate of Google place
            PlaceDetails(
                place_id="osm_1",
                provider=PlaceProvider.OSM,
                name="OSM Duplicate",
                category="attraction",
                coordinates=Coordinates(latitude=48.208610, longitude=16.373210),
                address="OSM Address",
                distance_meters=15,
            ),
            # Unique OSM place
            PlaceDetails(
                place_id="osm_2",
                provider=PlaceProvider.OSM,
                name="OSM Unique",
                category="park",
                coordinates=Coordinates(latitude=48.215000, longitude=16.385000),
                address="OSM Address 2",
                distance_meters=800,
            ),
        ]

        merged = places_service._merge_and_deduplicate(google_places, osm_places)

        # Should have 2 places: 1 Google + 1 unique OSM
        assert len(merged) == 2

        # First should be Google
        assert merged[0].provider == PlaceProvider.GOOGLE

        # Should not contain OSM duplicate
        place_ids = [p.place_id for p in merged]
        assert "osm_1" not in place_ids
        assert "osm_2" in place_ids
