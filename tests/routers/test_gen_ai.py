from unittest.mock import MagicMock

from pydantic_extra_types.language_code import LanguageAlpha2

from service.db import ServiceDAL, UsersTable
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
        language_en: LanguageAlpha2,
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
        place, _ = await async_service_dal.places_dal.add_new_place(place_details, language_en)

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
        language_en: LanguageAlpha2,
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
        await async_service_dal.places_dal.add_new_place(place_details, language_en)

        # Request place details - should call GenAI agent
        with mock_genai_agent(mock_agent_result):
            response = post_request(
                "/gen-ai/place-details",
                test_client,
                payload={"google_place_id": place_details.place_id},
            )

        assert response["summary"] == sample_ai_response.summary
        assert response["highlights"] == sample_ai_response.highlights

    async def test_genai_result_saved_to_cache(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
        language_en: LanguageAlpha2,
    ):
        """Test that GenAI result is saved to database cache after generation."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database (without cached result)
        place_details = PlaceDetails(
            place_id="save_cache_place_789",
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

        # Request place details - triggers GenAI and cache save
        with mock_genai_agent(mock_agent_result):
            post_request(
                "/gen-ai/place-details",
                test_client,
                payload={"google_place_id": place_details.place_id},
            )

        # Verify result is now cached
        cached_after = await async_service_dal.gen_ai_dal.get_result_by_place_id(place.id, test_user.preferred_language)
        assert cached_after is not None
        assert cached_after.summary == sample_ai_response.summary
        assert cached_after.highlights == sample_ai_response.highlights

    async def test_cache_is_language_specific(
        self,
        async_service_dal: ServiceDAL,
        users: list[UsersTable],
        sample_ai_response: PlaceDetailsAiResponse,
        mock_agent_result: MagicMock,
        language_en: LanguageAlpha2,
    ):
        """Test that cache lookup is language-specific."""
        test_user = users[0]
        test_client = await get_test_client(test_user)

        # Create a place in the database
        place_details = PlaceDetails(
            place_id="lang_specific_place",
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
        await async_service_dal.gen_ai_dal.add_new_result(place.id, sample_ai_response, different_language)

        # Request place details - should call GenAI since no cache for user's language
        with mock_genai_agent(mock_agent_result):
            response = post_request(
                "/gen-ai/place-details",
                test_client,
                payload={"google_place_id": place_details.place_id},
            )

        assert response["summary"] == sample_ai_response.summary

        # Verify result is now cached in user's preferred language
        cached_in_user_lang = await async_service_dal.gen_ai_dal.get_result_by_place_id(
            place.id, test_user.preferred_language
        )
        assert cached_in_user_lang is not None
