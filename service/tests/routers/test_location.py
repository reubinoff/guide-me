from unittest.mock import AsyncMock, patch

from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL, UsersTable
from service.logic.places import get_places_service
from service.main import app
from service.models.location import (
    Address,
    Coordinates,
    GeocodingResult,
    NearbySearchResult,
    PlaceDetails,
    PlaceProvider,
)
from tests.helpers import get_request, get_test_client


def _geocoding_result(coords: Coordinates) -> GeocodingResult:
    return GeocodingResult(
        coordinates=coords,
        address=Address(formatted_address="Stephansplatz, Vienna, Austria"),
        place_id="ChIJ_test_geo",
    )


def _nearby_result(coords: Coordinates) -> NearbySearchResult:
    return NearbySearchResult(
        query_location=coords,
        query_address="Stephansplatz, Vienna, Austria",
        radius_meters=100,
        total_found=1,
        places=[
            PlaceDetails(
                place_id="place_loc_1",
                provider=PlaceProvider.GOOGLE,
                name="Test Restaurant",
                address="123 Test St",
                coordinates=coords,
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=50.0,
            )
        ],
    )


class TestLocationStreetEndpoint:
    async def test_get_street_returns_geocoding_result(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        vienna_coordinates: Coordinates,
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        mock_result = _geocoding_result(vienna_coordinates)
        with patch("service.routers.location.GoogleMapsService") as mock_gms:
            instance = mock_gms.return_value
            instance.reverse_geocode = AsyncMock(return_value=mock_result)
            response = get_request(
                f"/location/street?latitude={vienna_coordinates.latitude}&longitude={vienna_coordinates.longitude}",
                test_client,
            )

        assert response["address"]["formatted_address"] == "Stephansplatz, Vienna, Austria"
        assert response["place_id"] == "ChIJ_test_geo"

    async def test_get_street_uses_user_preferred_language(
        self,
        async_service_dal: ServiceDAL,
        language_he: LanguageAlpha2,
    ):
        test_user = UsersTable(
            email="hebrew_user@example.com",
            name="Hebrew User",
            picture=None,
            google_id="google_he_loc",
        )
        test_user = await async_service_dal.users_dal.add_user(test_user)
        await async_service_dal.users_dal.update_user_preferred_language(test_user.id, language_he)
        test_user = await async_service_dal.users_dal.get_user_by_id(test_user.id)
        test_client = await get_test_client(test_user)

        coords = Coordinates(latitude=48.208, longitude=16.373)
        mock_result = _geocoding_result(coords)
        with patch("service.routers.location.GoogleMapsService") as mock_gms:
            instance = mock_gms.return_value
            instance.reverse_geocode = AsyncMock(return_value=mock_result)
            get_request(
                f"/location/street?latitude={coords.latitude}&longitude={coords.longitude}",
                test_client,
            )
            instance.reverse_geocode.assert_called_once()
            call_args = instance.reverse_geocode.call_args
            assert call_args[0][1] == "he"


class TestLocationNearbyEndpoint:
    async def test_get_nearby_returns_places(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        vienna_coordinates: Coordinates,
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        mock_result = _nearby_result(vienna_coordinates)
        mock_svc = AsyncMock()
        mock_svc.find_nearby_places = AsyncMock(return_value=mock_result)
        app.dependency_overrides[get_places_service] = lambda: mock_svc
        try:
            response = get_request(
                f"/location/nearby?latitude={vienna_coordinates.latitude}&longitude={vienna_coordinates.longitude}&radius=100",
                test_client,
            )
        finally:
            app.dependency_overrides.pop(get_places_service, None)

        assert response["total_found"] == 1
        assert len(response["places"]) == 1
        assert response["places"][0]["name"] == "Test Restaurant"
        assert response["places"][0]["id"] is not None

    async def test_nearby_caches_places_in_db(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        vienna_coordinates: Coordinates,
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        mock_result = _nearby_result(vienna_coordinates)
        mock_svc = AsyncMock()
        mock_svc.find_nearby_places = AsyncMock(return_value=mock_result)
        app.dependency_overrides[get_places_service] = lambda: mock_svc
        try:
            get_request(
                f"/location/nearby?latitude={vienna_coordinates.latitude}&longitude={vienna_coordinates.longitude}&radius=100",
                test_client,
            )
        finally:
            app.dependency_overrides.pop(get_places_service, None)

        saved = await async_service_dal.places_dal.get_place_by_provider_id("place_loc_1")
        assert saved is not None
        assert saved.provider_id == "place_loc_1"

    async def test_nearby_invalid_coordinates_returns_422(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
    ):
        test_user = users[0]
        test_client = await get_test_client(test_user)

        response = test_client.get("/location/nearby?latitude=999&longitude=16.3&radius=100")
        assert response.status_code == 422
