import re

import aiohttp
import pytest
from aioresponses import aioresponses

from service.logic.places.places_client import PlacesClient
from service.models.location import Coordinates

API_KEY = "test-api-key"
BASE_URL = "https://places.googleapis.com/v1"
GEOCODING_URL = "https://maps.googleapis.com/maps/api/geocode/json"


@pytest.fixture
def client() -> PlacesClient:
    return PlacesClient(api_key=API_KEY)


@pytest.fixture
def coords() -> Coordinates:
    return Coordinates(latitude=48.208493, longitude=16.373077)


class TestMakeRequestGET:
    async def test_get_request_returns_json(self, client: PlacesClient):
        with aioresponses() as m:
            m.get("https://example.com/api", payload={"result": "ok"})
            result = await client._make_request("GET", "https://example.com/api")
        assert result == {"result": "ok"}

    async def test_post_request_returns_json(self, client: PlacesClient):
        with aioresponses() as m:
            m.post("https://example.com/api", payload={"created": True})
            result = await client._make_request("POST", "https://example.com/api", json_body={"data": 1})
        assert result == {"created": True}

    async def test_unsupported_method_raises_value_error(self, client: PlacesClient):
        with pytest.raises(ValueError, match="Unsupported HTTP method"):
            await client._make_request("DELETE", "https://example.com/api")


class TestHandleResponseErrors:
    async def test_non_200_status_raises_client_response_error(self, client: PlacesClient):
        with aioresponses() as m:
            m.get("https://example.com/api", status=403, body="Forbidden")
            with pytest.raises(aiohttp.ClientResponseError):
                await client._make_request("GET", "https://example.com/api")

    async def test_client_error_is_reraised(self, client: PlacesClient):
        with aioresponses() as m:
            m.get("https://example.com/api", exception=aiohttp.ClientConnectionError("connection refused"))
            with pytest.raises(aiohttp.ClientConnectionError):
                await client._make_request("GET", "https://example.com/api")


class TestSearchNearby:
    async def test_search_nearby_returns_places(self, client: PlacesClient, coords: Coordinates):
        payload = {"places": [{"id": "place_1", "displayName": {"text": "Test Place"}}]}
        with aioresponses() as m:
            m.post(f"{BASE_URL}/places:searchNearby", payload=payload)
            result = await client.search_nearby(
                coordinates=coords,
                radius=500,
                included_types=["restaurant"],
                excluded_types=set(),
            )
        assert "places" in result
        assert len(result["places"]) == 1


class TestGetPlaceDetails:
    async def test_get_place_details_returns_data(self, client: PlacesClient):
        payload = {"id": "ChIJ_test", "displayName": {"text": "Test Place"}, "photos": []}
        with aioresponses() as m:
            m.get(re.compile(rf"{BASE_URL}/places/ChIJ_test.*"), payload=payload)
            result = await client.get_place_details("places/ChIJ_test", fields=["id", "displayName"])
        assert result["id"] == "ChIJ_test"

    async def test_get_place_details_appends_language_code(self, client: PlacesClient):
        payload = {"id": "ChIJ_test", "displayName": {"text": "Testort"}}
        with aioresponses() as m:
            m.get(re.compile(rf"{BASE_URL}/places/ChIJ_test\?languageCode=de"), payload=payload)
            result = await client.get_place_details("places/ChIJ_test", language_code="de")
        assert result["id"] == "ChIJ_test"


class TestReverseGeocode:
    async def test_reverse_geocode_returns_result(self, client: PlacesClient, coords: Coordinates):
        payload = {"status": "OK", "results": [{"formatted_address": "123 Test St"}]}
        with aioresponses() as m:
            m.get(re.compile(rf"{GEOCODING_URL}\?.*"), payload=payload)
            result = await client.reverse_geocode(coords, language_code="en")
        assert result["status"] == "OK"

    async def test_reverse_geocode_raises_on_non_ok_status(self, client: PlacesClient, coords: Coordinates):
        payload = {"status": "ZERO_RESULTS", "results": []}
        with aioresponses() as m:
            m.get(re.compile(rf"{GEOCODING_URL}\?.*"), payload=payload)
            with pytest.raises(ValueError, match="Geocoding API error"):
                await client.reverse_geocode(coords)


class TestGetPhotoUrl:
    def test_photo_url_with_default_width(self, client: PlacesClient):
        url = client.get_photo_url("photos/abc123")
        assert f"{BASE_URL}/photos/abc123/media" in url
        assert "maxWidthPx=400" in url
        assert f"key={API_KEY}" in url
        assert "maxHeightPx" not in url

    def test_photo_url_with_custom_dimensions(self, client: PlacesClient):
        url = client.get_photo_url("photos/abc123", max_width=800, max_height=600)
        assert "maxWidthPx=800" in url
        assert "maxHeightPx=600" in url
