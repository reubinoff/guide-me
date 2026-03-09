from unittest.mock import AsyncMock, patch

from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL, UsersTable
from service.logic.genai.models import PlaceDetailsAiResponse
from service.models.location import Coordinates, PlaceDetails, PlaceProvider
from tests.helpers import get_request, get_test_client, post_request, post_request_streaming
from tests.mocks import mock_genai_agent_streaming


class TestGenAiRouterCache:
    """Tests for GenAI router caching behavior."""

    async def test_returns_cached_result_when_exists_and_agent_not_called(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        language_en: LanguageAlpha2,
    ):
        """Test that cached results are returned without calling GenAI agent."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database
        place_details = PlaceDetails(
            place_id="cached_place_123",
            provider=PlaceProvider.GOOGLE,
            name="Cached Test Place",
            address="123 Cache Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="restaurant",
            rating=4.5,
            user_ratings_total=100,
            distance_meters=500.0,
        )
        place, _ = await async_service_dal.places_dal.add_new_place(place_details, language_en)

        # Add a cached result for this place (using the summary string)
        await async_service_dal.gen_ai_dal.update_new_ai_result(
            place.id, test_user.preferred_language, summary=sample_ai_response.summary
        )

        # Mock the agent to verify it's NOT called when cache exists
        with patch("service.logic.genai.genai_agent_guide.agent") as mock_agent:
            mock_agent.run_stream = AsyncMock()

            # Request place details using internal place_id
            response = post_request_streaming(
                f"/gen-ai/place/{place.id}/details",
                test_client,
            )

            # Verify agent.run_stream was NOT called since we have cached result
            mock_agent.run_stream.assert_not_called()

        # Verify response contains the cached summary
        assert response == sample_ai_response.summary

    async def test_calls_genai_when_no_cache(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        language_en: LanguageAlpha2,
    ):
        """Test that GenAI agent is called when no cached result exists."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database (without cached result)
        place_details = PlaceDetails(
            place_id="uncached_place_456",
            provider=PlaceProvider.GOOGLE,
            name="Uncached Test Place",
            address="456 Fresh Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="museum",
            rating=4.8,
            user_ratings_total=200,
            distance_meters=300.0,
        )
        place, _ = await async_service_dal.places_dal.add_new_place(place_details, language_en)

        # Request place details using internal place_id - should call GenAI agent
        with mock_genai_agent_streaming(sample_ai_response.summary):
            response = post_request_streaming(
                f"/gen-ai/place/{place.id}/details",
                test_client,
            )

        assert response == sample_ai_response.summary

    async def test_genai_result_saved_to_cache(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        language_en: LanguageAlpha2,
    ):
        """Test that GenAI result is saved to database cache after generation."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database (without cached result)
        place_details = PlaceDetails(
            place_id="save_cache_place_789",
            provider=PlaceProvider.GOOGLE,
            name="Save Cache Test Place",
            address="789 Save Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="park",
            rating=4.6,
            user_ratings_total=150,
            distance_meters=400.0,
        )
        place, _ = await async_service_dal.places_dal.add_new_place(place_details, language_en)

        # Verify no cached result exists
        cached_before = await async_service_dal.gen_ai_dal.get_result_by_place_id(
            place.id, test_user.preferred_language
        )
        assert cached_before is None

        # Request place details using internal place_id - triggers GenAI and cache save
        with mock_genai_agent_streaming(sample_ai_response.summary):
            post_request_streaming(
                f"/gen-ai/place/{place.id}/details",
                test_client,
            )

        # Verify result is now cached
        cached_after = await async_service_dal.gen_ai_dal.get_result_by_place_id(place.id, test_user.preferred_language)
        assert cached_after is not None
        assert cached_after.summary == sample_ai_response.summary

    async def test_cache_is_language_specific(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        language_en: LanguageAlpha2,
    ):
        """Test that cache lookup is language-specific."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database
        place_details = PlaceDetails(
            place_id="lang_specific_place",
            provider=PlaceProvider.GOOGLE,
            name="Language Specific Place",
            address="123 Lang Street",
            coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
            category="museum",
            rating=4.5,
            user_ratings_total=100,
            distance_meters=500.0,
        )
        place, _ = await async_service_dal.places_dal.add_new_place(place_details, language_en)

        # Cache result in a different language than user's preferred language
        different_language = LanguageAlpha2("de") if test_user.preferred_language != "de" else LanguageAlpha2("fr")
        await async_service_dal.gen_ai_dal.update_new_ai_result(
            place.id, different_language, summary=sample_ai_response.summary
        )

        # Request place details using internal place_id - should call GenAI since no cache for user's language
        with mock_genai_agent_streaming(sample_ai_response.summary):
            response = post_request_streaming(
                f"/gen-ai/place/{place.id}/details",
                test_client,
            )

        assert response == sample_ai_response.summary

        # Verify result is now cached in user's preferred language
        cached_in_user_lang = await async_service_dal.gen_ai_dal.get_result_by_place_id(
            place.id, test_user.preferred_language
        )
        assert cached_in_user_lang is not None


class TestGenAiRouterPlaceNotFound:
    """Tests for GenAI router when place is not found."""

    async def test_returns_404_when_place_does_not_exist(
        self,
        async_service_dal: ServiceDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that 404 is returned when place does not exist at all."""
        # Create a user with English preferred language
        test_user = UsersTable(
            email="test_404_user@example.com",
            name="Test 404 User",
            picture="https://example.com/picture.jpg",
            google_id="google_404_123",
            preferred_language=language_en,
        )
        test_user = await async_service_dal.users_dal.add_user(test_user)
        test_client = await get_test_client(test_user)

        # Request a place with non-existent internal ID
        nonexistent_place_id = 99999
        response = post_request(
            f"/gen-ai/place/{nonexistent_place_id}/details",
            test_client,
            expected_status=404,
        )

        assert "not found" in response["detail"].lower()

    async def test_falls_back_to_any_translation_when_preferred_unavailable(
        self,
        async_service_dal: ServiceDAL,
        sample_ai_response: PlaceDetailsAiResponse,
        language_he: LanguageAlpha2,
        language_en: LanguageAlpha2,
    ):
        """Test that when no translation exists in user's language, it falls back to any available translation."""
        test_user = UsersTable(
            email="test_no_translation_user@example.com",
            name="Test No Translation User",
            picture="https://example.com/picture.jpg",
            google_id="google_no_trans_123",
            preferred_language=language_en,
        )
        test_user = await async_service_dal.users_dal.add_user(test_user)
        test_client = await get_test_client(test_user)

        place_details_he = PlaceDetails(
            place_id="place_with_hebrew_only",
            provider=PlaceProvider.GOOGLE,
            name="מסעדה ישראלית",
            address="רחוב הרצל 123, תל אביב",
            coordinates=Coordinates(latitude=32.0853, longitude=34.7818),
            category="restaurant",
            rating=4.5,
            user_ratings_total=100,
            distance_meters=500.0,
        )
        place, _ = await async_service_dal.places_dal.add_new_place(place_details_he, language_he)

        with (
            patch("service.routers.gen_ai._fetch_and_create_translation", return_value=None),
            mock_genai_agent_streaming(sample_ai_response.summary),
        ):
            response = post_request_streaming(
                f"/gen-ai/place/{place.id}/details",
                test_client,
            )

        assert response == sample_ai_response.summary
