from datetime import datetime, timedelta
from unittest.mock import MagicMock

from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import PlacesHistoryTable, ServiceDAL, UsersTable
from service.logic.genai.models import PlaceDetailsAiResponse
from service.models.location import Coordinates
from tests.helpers import get_request, get_test_client, get_test_client_by_id, post_request
from tests.mocks import mock_genai_agent

# Test Classes


class TestPlacesRouter:
    """Test suite for /places router endpoints."""

    async def test_get_places(self, user_history: list[PlacesHistoryTable], async_service_dal: ServiceDAL):
        """Test retrieving places history for a user."""
        user = user_history[0].user_id
        history_for_test_user = [ph for ph in user_history if ph.user_id == user]
        test_client = await get_test_client_by_id(user, async_service_dal)

        history = get_request("/places", test_client)
        assert len(history) == len(history_for_test_user)
        for item in history:
            assert item["place_id"] in [ph.place_id for ph in history_for_test_user]


class TestFullUserFlow:
    """Integration tests for complete user flow: nearby places → gen AI → history."""

    async def test_complete_user_journey(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        mock_aiohttp,
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
        vienna_coordinates: Coordinates,
        language_en: LanguageAlpha2,
    ):
        """
        Test the complete user journey:
        1. User requests nearby places
        2. User selects a place and requests AI-generated details
        3. User retrieves their history
        """
        # Setup: Select a test user
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Step 1: Request nearby places
        nearby_response = get_request(
            f"/location/nearby?latitude={vienna_coordinates.latitude}&longitude={vienna_coordinates.longitude}&radius=100",
            test_client,
        )

        # Validate nearby response structure
        assert "places" in nearby_response
        assert "total_found" in nearby_response
        assert len(nearby_response["places"]) > 0
        places_found = nearby_response["places"]

        # Select first place from nearby results
        selected_place = places_found[0]
        google_place_id = selected_place["place_id"]
        place_name = selected_place["name"]

        # Verify place was saved to database
        saved_place = await async_service_dal.places_dal.get_place_by_google_place_id(google_place_id)
        assert saved_place is not None
        assert saved_place.google_place_id == google_place_id

        # Verify translation was saved
        place_with_translation = await async_service_dal.places_dal.get_place_with_translation(
            google_place_id, language_en
        )
        assert place_with_translation is not None
        _, translation = place_with_translation
        assert translation.name == place_name

        # Step 2: Request AI-generated place details
        with mock_genai_agent(mock_agent_result):
            ai_response = post_request(
                "/gen-ai/place-details",
                test_client,
                payload={"google_place_id": google_place_id},
            )

        # Validate AI response structure
        assert "summary" in ai_response
        assert "highlights" in ai_response
        assert ai_response["summary"] == sample_ai_response.summary
        assert ai_response["highlights"] == sample_ai_response.highlights
        assert len(ai_response["highlights"]) > 0

        # Verify place was added to user's history
        since = datetime.now() - timedelta(days=1)
        history_entries = await async_service_dal.places_history_dal.get_places_by_user(
            test_user.email, since, 100, language_en
        )
        assert len(history_entries) == 1
        assert history_entries[0].place.google_place_id == google_place_id

        # Step 3: Retrieve user's places history
        history_response = get_request("/places", test_client)

        # Validate history response
        assert isinstance(history_response, list)
        assert len(history_response) == 1
        history_item = history_response[0]
        assert "place_id" in history_item
        assert "place_name" in history_item
        assert history_item["place_name"] == place_name

    async def test_multiple_places_interaction(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        mock_aiohttp,
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
        vienna_coordinates: Coordinates,
    ):
        """
        Test user interacting with multiple places:
        1. Request nearby places
        2. Request AI details for multiple places
        3. Verify all places appear in history
        """
        # Setup
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Step 1: Get nearby places
        nearby_response = get_request(
            f"/location/nearby?latitude={vienna_coordinates.latitude}&longitude={vienna_coordinates.longitude}&radius=100",
            test_client,
        )
        places_found = nearby_response["places"]
        assert len(places_found) > 0

        # Step 2: Request AI details for first 3 places (or all if less than 3)
        num_places_to_query = min(3, len(places_found))
        queried_place_ids = []

        with mock_genai_agent(mock_agent_result):
            for i in range(num_places_to_query):
                place = places_found[i]
                google_place_id = place["place_id"]
                queried_place_ids.append(google_place_id)

                ai_response = post_request(
                    "/gen-ai/place-details",
                    test_client,
                    payload={"google_place_id": google_place_id},
                )
                assert ai_response["summary"] == sample_ai_response.summary

        # Step 3: Verify all places are in history
        history_response = get_request("/places", test_client)
        assert len(history_response) == num_places_to_query

        # Verify each queried place appears in history
        history_place_ids = {item["place_id"] for item in history_response}
        for place_id in queried_place_ids:
            # Get the internal ID from the database
            place_record = await async_service_dal.places_dal.get_place_by_google_place_id(place_id)
            assert place_record is not None
            assert place_record.id in history_place_ids

    async def test_place_not_found_error(
        self,
        users: list[UsersTable],
        mock_aiohttp,
    ):
        """Test error handling when requesting AI details for non-existent place."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Try to get AI details for a place that doesn't exist in DB
        non_existent_place_id = "ChIJNonExistentPlaceId123456"
        response = post_request(
            "/gen-ai/place-details",
            test_client,
            payload={"google_place_id": non_existent_place_id},
            expected_status=404,
        )

        # Verify error response
        assert "detail" in response
