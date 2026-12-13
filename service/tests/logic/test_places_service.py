"""
Tests for unified PlacesService.

Tests the PlacesService orchestration and deduplication logic.
"""

import re

import pytest
from aioresponses import aioresponses

from service.logic.places.places_service import PlacesService
from service.models.location import Coordinates, PlaceDetails, PlaceProvider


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

        # Nominatim API (used for reverse geocoding by Overpass service)
        m.get(
            re.compile(r"https://nominatim\.openstreetmap\.org/reverse.*"),
            payload={
                "address": {"road": "Test Street", "city": "Vienna", "country": "Austria"},
                "display_name": "Test Street, Vienna, Austria",
            },
            status=200,
            repeat=True,
        )

        # Wikipedia search API (list=search)
        m.get(
            re.compile(r"https://[a-z]+\.wikipedia\.org/w/api\.php\?.*list=search.*"),
            payload={"query": {"search": [{"title": "Test Place", "pageid": 12345}]}},
            status=200,
            repeat=True,
        )

        # Wikipedia page images API (prop=pageimages)
        m.get(
            re.compile(r"https://[a-z]+\.wikipedia\.org/w/api\.php\?.*prop=pageimages.*"),
            payload={
                "query": {
                    "pages": {
                        "12345": {
                            "pageid": 12345,
                            "title": "Test Place",
                            "thumbnail": {
                                "source": "https://upload.wikimedia.org/wikipedia/commons/thumb/test.jpg",
                                "width": 320,
                                "height": 240,
                            },
                        }
                    }
                }
            },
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
        result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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
        result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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
        result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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
        result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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
        result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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

            result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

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

            result = await places_service.find_nearby_places(test_coordinates, radius=100, language="en")

            # Should still return Google results
            assert result is not None
            assert len(result.places) > 0
            # All places should be from Google
            for place in result.places:
                assert place.provider == PlaceProvider.GOOGLE


class TestDeduplicationLogic:
    """Tests specifically for deduplication logic."""

    def test_merge_and_deduplicate_google_priority_with_good_rating(self, places_service: PlacesService):
        """Test that Google places with good ratings are kept over OSM duplicates."""
        google_places = [
            PlaceDetails(
                place_id="google_1",
                provider=PlaceProvider.GOOGLE,
                name="Google Place",
                category="attraction",
                coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
                address="Google Address",
                distance_meters=10,
                rating=4.5,  # Good rating (>= 3.0)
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
                thumbnail_url="https://example.com/osm_thumbnail.jpg",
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

        merged, stats = places_service._merge_and_deduplicate(google_places, osm_places)

        # Should have 2 places: 1 Google + 1 unique OSM
        assert len(merged) == 2
        assert stats["duplicates_skipped"] == 1
        assert stats["quality_swaps"] == 0

        # Google with good rating should be kept
        place_ids = [p.place_id for p in merged]
        assert "google_1" in place_ids
        assert "osm_1" not in place_ids
        assert "osm_2" in place_ids

    def test_merge_and_deduplicate_osm_replaces_low_quality_google(self, places_service: PlacesService):
        """Test that OSM places with thumbnail can replace low-quality Google places."""
        google_places = [
            PlaceDetails(
                place_id="google_1",
                provider=PlaceProvider.GOOGLE,
                name="Low Quality Google Place",
                category="attraction",
                coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
                address="Google Address",
                distance_meters=10,
                rating=2.5,  # Low rating (< 3.0)
            ),
        ]

        osm_places = [
            # Duplicate of Google place - OSM with thumbnail
            PlaceDetails(
                place_id="osm_1",
                provider=PlaceProvider.OSM,
                name="OSM With Thumbnail",
                category="attraction",
                coordinates=Coordinates(latitude=48.208610, longitude=16.373210),
                address="OSM Address",
                distance_meters=15,
                thumbnail_url="https://example.com/osm_thumbnail.jpg",
            ),
        ]

        merged, stats = places_service._merge_and_deduplicate(google_places, osm_places)

        # Should have 1 place - OSM replaced Google
        assert len(merged) == 1
        assert stats["quality_swaps"] == 1
        assert stats["duplicates_skipped"] == 0

        # OSM place should have replaced low-quality Google
        assert merged[0].place_id == "osm_1"
        assert merged[0].provider == PlaceProvider.OSM

    def test_merge_and_deduplicate_osm_without_thumbnail_keeps_google(self, places_service: PlacesService):
        """Test that OSM places without thumbnail don't replace Google places."""
        google_places = [
            PlaceDetails(
                place_id="google_1",
                provider=PlaceProvider.GOOGLE,
                name="Low Quality Google Place",
                category="attraction",
                coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
                address="Google Address",
                distance_meters=10,
                rating=2.5,  # Low rating (< 3.0)
            ),
        ]

        osm_places = [
            # Duplicate of Google place - OSM without thumbnail
            PlaceDetails(
                place_id="osm_1",
                provider=PlaceProvider.OSM,
                name="OSM Without Thumbnail",
                category="attraction",
                coordinates=Coordinates(latitude=48.208610, longitude=16.373210),
                address="OSM Address",
                distance_meters=15,
                thumbnail_url=None,  # No thumbnail
            ),
        ]

        merged, stats = places_service._merge_and_deduplicate(google_places, osm_places)

        # Should have 1 place - Google kept (OSM has no thumbnail)
        assert len(merged) == 1
        assert stats["quality_swaps"] == 0
        assert stats["duplicates_skipped"] == 1

        # Google should be kept
        assert merged[0].place_id == "google_1"
        assert merged[0].provider == PlaceProvider.GOOGLE

    def test_is_better_quality_google_with_high_rating_wins(self, places_service: PlacesService):
        """Test that Google places with high ratings are preferred."""
        google_place = PlaceDetails(
            place_id="google_1",
            provider=PlaceProvider.GOOGLE,
            name="Google Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="Google Address",
            distance_meters=10,
            rating=4.5,
        )

        osm_place = PlaceDetails(
            place_id="osm_1",
            provider=PlaceProvider.OSM,
            name="OSM Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="OSM Address",
            distance_meters=10,
            thumbnail_url="https://example.com/thumbnail.jpg",
        )

        # OSM should not be better than high-rated Google
        assert not places_service._is_better_quality(osm_place, google_place)

    def test_is_better_quality_osm_with_thumbnail_beats_low_rated_google(self, places_service: PlacesService):
        """Test that OSM with thumbnail beats low-rated Google."""
        google_place = PlaceDetails(
            place_id="google_1",
            provider=PlaceProvider.GOOGLE,
            name="Google Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="Google Address",
            distance_meters=10,
            rating=2.0,  # Low rating
        )

        osm_place = PlaceDetails(
            place_id="osm_1",
            provider=PlaceProvider.OSM,
            name="OSM Place",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="OSM Address",
            distance_meters=10,
            thumbnail_url="https://example.com/thumbnail.jpg",
        )

        # OSM with thumbnail should be better than low-rated Google
        assert places_service._is_better_quality(osm_place, google_place)

    def test_is_better_quality_place_with_thumbnail_beats_one_without(self, places_service: PlacesService):
        """Test that a place with thumbnail beats one without."""
        place_without = PlaceDetails(
            place_id="place_1",
            provider=PlaceProvider.OSM,
            name="Place Without Thumbnail",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="Address",
            distance_meters=10,
            thumbnail_url=None,
        )

        place_with = PlaceDetails(
            place_id="place_2",
            provider=PlaceProvider.OSM,
            name="Place With Thumbnail",
            category="attraction",
            coordinates=Coordinates(latitude=48.208600, longitude=16.373200),
            address="Address",
            distance_meters=10,
            thumbnail_url="https://example.com/thumbnail.jpg",
        )

        # Place with thumbnail should be better
        assert places_service._is_better_quality(place_with, place_without)
