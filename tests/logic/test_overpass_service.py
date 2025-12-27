"""
Tests for Overpass API Places functionality.

Tests the OverpassService and OverpassClient for fetching places from OpenStreetMap.
"""

import pytest
from aioresponses import aioresponses

from service.models.location import PlaceProvider
from service.logic.places.overpass_client import OverpassClient
from service.logic.places.overpass_service import OverpassService
from service.models.location import Coordinates


@pytest.fixture
def overpass_result_data() -> dict:
    """Mock Overpass API response with sample OSM data."""
    return {
        "elements": [
            {
                "type": "node",
                "id": 123456789,
                "lat": 48.208600,
                "lon": 16.373200,
                "tags": {
                    "name": "St. Stephen's Cathedral",
                    "tourism": "attraction",
                    "historic": "church",
                    "addr:street": "Stephansplatz",
                    "addr:housenumber": "3",
                    "addr:city": "Vienna",
                    "addr:postcode": "1010",
                    "addr:country": "Austria",
                },
            },
            {
                "type": "way",
                "id": 987654321,
                "center": {"lat": 48.209100, "lon": 16.374500},
                "tags": {
                    "name": "Vienna State Opera",
                    "tourism": "attraction",
                    "amenity": "theatre",
                    "addr:street": "Opernring",
                    "addr:housenumber": "2",
                    "addr:city": "Vienna",
                },
            },
            {
                "type": "node",
                "id": 111222333,
                "lat": 48.207800,
                "lon": 16.372900,
                "tags": {
                    "name": "Graben Column",
                    "historic": "monument",
                    "tourism": "attraction",
                },
            },
            # Node without name - should be filtered out
            {
                "type": "node",
                "id": 444555666,
                "lat": 48.208000,
                "lon": 16.373000,
                "tags": {
                    "tourism": "information",
                },
            },
        ]
    }


@pytest.fixture
def mock_overpass_api(overpass_result_data: dict):
    """Mock Overpass API endpoint and related services."""
    import re

    with aioresponses() as m:
        # Mock Overpass API
        m.post(
            "https://overpass-api.de/api/interpreter",
            payload=overpass_result_data,
            status=200,
            repeat=True,
        )

        # Mock Nominatim API (used for reverse geocoding) - match any query params
        m.get(
            re.compile(r"https://nominatim\.openstreetmap\.org/reverse.*"),
            payload={
                "address": {"road": "Test Street", "city": "Vienna", "country": "Austria"},
                "display_name": "Test Street, Vienna, Austria",
            },
            status=200,
            repeat=True,
        )

        # Mock Wikipedia search API (list=search)
        m.get(
            re.compile(r"https://[a-z]+\.wikipedia\.org/w/api\.php\?.*list=search.*"),
            payload={"query": {"search": [{"title": "Test Place", "pageid": 12345}]}},
            status=200,
            repeat=True,
        )

        # Mock Wikipedia page images API (prop=pageimages)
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
def overpass_client() -> OverpassClient:
    """Create OverpassClient instance."""
    return OverpassClient()


@pytest.fixture
def overpass_service() -> OverpassService:
    """Create OverpassService instance."""
    return OverpassService()


class TestOverpassClient:
    """Tests for OverpassClient."""

    @pytest.mark.asyncio
    async def test_build_query(self, overpass_client: OverpassClient, test_coordinates: Coordinates):
        """Test Overpass QL query building."""
        query = overpass_client._build_query(
            test_coordinates,
            radius=100,
            types=["tourism=museum", "historic=monument"],
        )

        assert "tourism" in query
        assert "museum" in query
        assert "historic" in query
        assert "monument" in query
        assert str(test_coordinates.latitude) in query
        assert str(test_coordinates.longitude) in query
        assert "100" in query  # radius

    @pytest.mark.asyncio
    async def test_search_nearby_success(
        self,
        mock_overpass_api,
        overpass_client: OverpassClient,
        test_coordinates: Coordinates,
    ):
        """Test successful Overpass API search."""
        elements = await overpass_client.search_nearby(test_coordinates, radius=500)

        assert len(elements) == 4
        assert elements[0]["tags"]["name"] == "St. Stephen's Cathedral"

    @pytest.mark.asyncio
    async def test_search_nearby_handles_error(
        self,
        overpass_client: OverpassClient,
        test_coordinates: Coordinates,
    ):
        """Test Overpass API error handling."""
        with aioresponses() as m:
            m.post(
                "https://overpass-api.de/api/interpreter",
                status=500,
                repeat=True,
            )

            elements = await overpass_client.search_nearby(test_coordinates, radius=500)
            assert elements == []


class TestOverpassService:
    """Tests for OverpassService."""

    @pytest.mark.asyncio
    async def test_search_nearby_returns_place_details(
        self,
        mock_overpass_api,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that search_nearby returns properly parsed PlaceDetails."""
        places = await overpass_service.search_nearby(test_coordinates, radius=500, language="en")

        # Should have 3 places (4th has no name and is filtered)
        assert len(places) == 3

        # Check first place
        first_place = places[0]
        assert first_place.provider == PlaceProvider.OSM
        assert first_place.place_id.startswith("osm_")
        assert first_place.name is not None
        assert first_place.coordinates is not None

    @pytest.mark.asyncio
    async def test_search_nearby_filters_nameless_places(
        self,
        mock_overpass_api,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that places without names are filtered out."""
        places = await overpass_service.search_nearby(test_coordinates, radius=500, language="en")

        # All places should have names
        for place in places:
            assert place.name is not None
            assert place.name != ""
            assert place.name != "Unknown"

    @pytest.mark.asyncio
    async def test_search_nearby_parses_addresses(
        self,
        mock_overpass_api,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that addresses are properly parsed from OSM tags."""
        places = await overpass_service.search_nearby(test_coordinates, radius=500, language="en")

        # Find the cathedral which has full address
        cathedral = next((p for p in places if "Stephen" in p.name), None)
        assert cathedral is not None
        assert "Stephansplatz" in cathedral.address
        assert "Vienna" in cathedral.address

    @pytest.mark.asyncio
    async def test_search_nearby_calculates_distance(
        self,
        mock_overpass_api,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that distances are calculated from query coordinates."""
        places = await overpass_service.search_nearby(test_coordinates, radius=500, language="en")

        for place in places:
            assert place.distance_meters >= 0
            assert place.distance_meters < 1000  # Should be nearby

    @pytest.mark.asyncio
    async def test_search_nearby_sorted_by_distance(
        self,
        mock_overpass_api,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that results are sorted by distance."""
        places = await overpass_service.search_nearby(test_coordinates, radius=500, language="en")

        distances = [p.distance_meters for p in places]
        assert distances == sorted(distances)

    @pytest.mark.asyncio
    async def test_provider_name(self, overpass_service: OverpassService):
        """Test that provider name is correctly set."""
        assert overpass_service.provider_name == PlaceProvider.OSM.value

    @pytest.mark.asyncio
    async def test_parse_element_extracts_types(
        self,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that OSM types are properly extracted."""
        element = {
            "type": "node",
            "id": 123,
            "lat": 48.208,
            "lon": 16.373,
            "tags": {
                "name": "Test Place",
                "tourism": "museum",
                "historic": "building",
            },
        }

        place = await overpass_service._parse_element(element, test_coordinates, language="en")

        assert place is not None
        assert "tourism=museum" in place.types
        assert "historic=building" in place.types

    @pytest.mark.asyncio
    async def test_parse_element_way_uses_center(
        self,
        overpass_service: OverpassService,
        test_coordinates: Coordinates,
    ):
        """Test that ways use center coordinates."""
        element = {
            "type": "way",
            "id": 456,
            "center": {"lat": 48.210, "lon": 16.375},
            "tags": {
                "name": "Test Way",
                "tourism": "attraction",
            },
        }

        place = await overpass_service._parse_element(element, test_coordinates, language="en")

        assert place is not None
        assert place.coordinates.latitude == 48.210
        assert place.coordinates.longitude == 16.375
