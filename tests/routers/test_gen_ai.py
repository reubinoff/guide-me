from unittest.mock import MagicMock

from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL, UsersTable
from service.db.tables import PlacesTable
from service.logic.genai.models import PlaceDetailsAiResponse
from service.models.location import Coordinates, PlaceDetails
from tests.helpers import get_test_client, post_request
from tests.mocks import mock_genai_agent


class TestGenAiRouterCache:
    """Tests for GenAI router caching behavior."""

    async def test_returns_cached_result_when_exists(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test that cached results are returned without calling GenAI agent."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database
        place_details = PlaceDetails(
            place_id="cached_place_123",
            name="Cached Test Place",
            address="123 Cache Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="restaurant",
            rating=4.5,
            user_ratings_total=100,
            distance_meters=500.0,
        )
        place = await async_service_dal.places_dal.add_new_place(place_details)

        # Add a cached result for this place
        await async_service_dal.gen_ai_dal.add_new_result(place.id, sample_ai_response, test_user.preferred_language)

        # Request place details - should return cached result without calling agent
        response = post_request(
            "/gen-ai/place-details",
            test_client,
            payload={"google_place_id": place_details.place_id},
        )

        assert response["summary"] == sample_ai_response.summary
        assert response["highlights"] == sample_ai_response.highlights

    async def test_calls_genai_when_no_cache(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
    ):
        """Test that GenAI agent is called when no cached result exists."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database (without cached result)
        place_details = PlaceDetails(
            place_id="uncached_place_456",
            name="Uncached Test Place",
            address="456 Fresh Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="museum",
            rating=4.8,
            user_ratings_total=200,
            distance_meters=300.0,
        )
        await async_service_dal.places_dal.add_new_place(place_details)

        # Request place details - should call GenAI agent
        with mock_genai_agent(mock_agent_result):
            response = post_request(
                "/gen-ai/place-details",
                test_client,
                payload={"google_place_id": place_details.place_id},
            )

        assert response["summary"] == sample_ai_response.summary
        assert response["highlights"] == sample_ai_response.highlights
