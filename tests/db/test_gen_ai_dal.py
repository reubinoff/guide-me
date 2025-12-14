import pytest
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.gwn_ai_dal import GenAiDAL
from service.db.places_dal import PlacesDAL
from service.db.tables.gen_ai_results import GenAiResultsTable
from service.db.tables.places import PlacesTable
from service.logic.genai.models import PlaceDetailsAiResponse
from service.models.location import PlaceDetails


@pytest.fixture
async def gen_ai_dal(db_session: AsyncSession) -> GenAiDAL:
    return GenAiDAL(db_session)


@pytest.fixture
async def persisted_place(
    places_dal: PlacesDAL, sample_place_details: PlaceDetails, language_en: LanguageAlpha2
) -> PlacesTable:
    """Create a place persisted in the database for testing."""
    place, _ = await places_dal.add_new_place(sample_place_details, language_en)
    return place


class TestGenAiDALAddNewResult:
    """Tests for adding a new GenAI result."""

    async def test_add_new_result_success(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        language: LanguageAlpha2 = LanguageAlpha2("en")
        result = await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, language)

        assert result is not None
        assert isinstance(result, GenAiResultsTable)
        assert result.place_id == persisted_place.id
        assert result.summary == sample_ai_response.summary
        assert result.language == language
        assert result.id is not None
        assert result.deleted_at is None

    async def test_add_new_result_multiple_languages(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test that we can add results for the same place in different languages."""
        result_en = await gen_ai_dal.add_new_result(
            persisted_place.id, sample_ai_response.summary, LanguageAlpha2("en")
        )
        result_de = await gen_ai_dal.add_new_result(
            persisted_place.id, sample_ai_response.summary, LanguageAlpha2("de")
        )

        assert result_en.id != result_de.id
        assert result_en.language == "en"
        assert result_de.language == "de"


class TestGenAiDALGetResultByPlaceId:
    """Tests for getting GenAI results by place ID."""

    async def test_get_existing_result(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        language: LanguageAlpha2 = LanguageAlpha2("en")
        added = await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, language)

        result = await gen_ai_dal.get_result_by_place_id(persisted_place.id, language)

        assert result is not None
        assert result.id == added.id
        assert result.place_id == persisted_place.id
        assert result.summary == sample_ai_response.summary

    async def test_get_result_nonexistent_place(self, gen_ai_dal: GenAiDAL):
        result = await gen_ai_dal.get_result_by_place_id(99999, LanguageAlpha2("en"))

        assert result is None

    async def test_get_result_wrong_language(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test that getting result with different language returns None."""
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("en"))

        result = await gen_ai_dal.get_result_by_place_id(persisted_place.id, LanguageAlpha2("de"))

        assert result is None

    async def test_get_result_correct_language_among_multiple(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test getting the correct language result when multiple languages exist."""
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("en"))
        result_de = await gen_ai_dal.add_new_result(
            persisted_place.id, sample_ai_response.summary, LanguageAlpha2("de")
        )

        result = await gen_ai_dal.get_result_by_place_id(persisted_place.id, LanguageAlpha2("de"))

        assert result is not None
        assert result.id == result_de.id
        assert result.language == "de"


class TestGenAiDALInvalidateResultByPlaceId:
    """Tests for invalidating GenAI results by place ID."""

    async def test_invalidate_single_result(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test invalidating a single result."""
        language: LanguageAlpha2 = LanguageAlpha2("en")
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, language)

        invalidated_count = await gen_ai_dal.invalidate_result_by_place_id(persisted_place.id)

        assert invalidated_count == 1
        result = await gen_ai_dal.get_result_by_place_id(persisted_place.id, language)
        assert result is None

    async def test_invalidate_multiple_languages(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test that invalidation affects all languages for a place."""
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("en"))
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("de"))
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("fr"))

        invalidated_count = await gen_ai_dal.invalidate_result_by_place_id(persisted_place.id)

        assert invalidated_count == 3
        assert await gen_ai_dal.get_result_by_place_id(persisted_place.id, LanguageAlpha2("en")) is None
        assert await gen_ai_dal.get_result_by_place_id(persisted_place.id, LanguageAlpha2("de")) is None
        assert await gen_ai_dal.get_result_by_place_id(persisted_place.id, LanguageAlpha2("fr")) is None

    async def test_invalidate_nonexistent_place(self, gen_ai_dal: GenAiDAL):
        """Test that invalidating a non-existent place returns 0."""
        invalidated_count = await gen_ai_dal.invalidate_result_by_place_id(99999)

        assert invalidated_count == 0

    async def test_invalidate_does_not_affect_other_places(
        self,
        gen_ai_dal: GenAiDAL,
        places_dal: PlacesDAL,
        sample_place_details: PlaceDetails,
        sample_ai_response: PlaceDetailsAiResponse,
        language_en: LanguageAlpha2,
    ):
        """Test that invalidation only affects the specified place."""
        # Create two places
        place1, _ = await places_dal.add_new_place(sample_place_details, language_en)
        sample_place_details.place_id = "another_place_id"
        place2, _ = await places_dal.add_new_place(sample_place_details, language_en)

        # Add results for both places
        await gen_ai_dal.add_new_result(place1.id, sample_ai_response.summary, LanguageAlpha2("en"))
        await gen_ai_dal.add_new_result(place2.id, sample_ai_response.summary, LanguageAlpha2("en"))

        # Invalidate only place1
        await gen_ai_dal.invalidate_result_by_place_id(place1.id)

        # Place1 result should be invalidated
        assert await gen_ai_dal.get_result_by_place_id(place1.id, LanguageAlpha2("en")) is None
        # Place2 result should still exist
        result2 = await gen_ai_dal.get_result_by_place_id(place2.id, LanguageAlpha2("en"))
        assert result2 is not None

    async def test_invalidate_already_invalidated(
        self,
        gen_ai_dal: GenAiDAL,
        persisted_place: PlacesTable,
        sample_ai_response: PlaceDetailsAiResponse,
    ):
        """Test that invalidating already invalidated results returns 0."""
        await gen_ai_dal.add_new_result(persisted_place.id, sample_ai_response.summary, LanguageAlpha2("en"))

        # First invalidation
        first_count = await gen_ai_dal.invalidate_result_by_place_id(persisted_place.id)
        assert first_count == 1

        # Second invalidation should return 0
        second_count = await gen_ai_dal.invalidate_result_by_place_id(persisted_place.id)
        assert second_count == 0
