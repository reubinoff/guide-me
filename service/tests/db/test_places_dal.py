from pydantic_extra_types.language_code import LanguageAlpha2

from service.db.places_dal import PlacesDAL
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places import PlacesTable
from service.models.location import Coordinates, PlaceDetails, PlaceProvider


class TestPlacesDALAddNewPlace:
    """Tests for adding a single place with translation."""

    async def test_add_new_place_creates_place_and_translation(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that adding a new place creates both place and translation records."""
        place, translation = await places_dal.add_new_place(sample_place_details_en, language_en)

        assert place is not None
        assert isinstance(place, PlacesTable)
        assert place.provider_id == sample_place_details_en.place_id
        assert place.latitude == sample_place_details_en.coordinates.latitude
        assert place.longitude == sample_place_details_en.coordinates.longitude
        assert place.thumbnail_url == sample_place_details_en.thumbnail_url

        assert translation is not None
        assert isinstance(translation, PlaceTranslationsTable)
        assert translation.place_id == place.id
        assert translation.language == language_en
        assert translation.name == sample_place_details_en.name
        assert translation.address == sample_place_details_en.address

    async def test_add_translation_to_existing_place(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        sample_place_details_he: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test adding a second language translation to existing place."""
        # Add place with English first
        place_en, trans_en = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Add Hebrew translation for same place
        place_he, trans_he = await places_dal.add_new_place(sample_place_details_he, language_he)

        # Should be the same place record
        assert place_en.id == place_he.id
        assert place_en.provider_id == place_he.provider_id

        # But different translations
        assert trans_en.id != trans_he.id
        assert trans_en.language == language_en
        assert trans_he.language == language_he
        assert trans_en.name == sample_place_details_en.name
        assert trans_he.name == sample_place_details_he.name

    async def test_add_same_place_same_language_returns_existing(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that adding same place/language combo returns existing records."""
        # Add place first time
        place1, trans1 = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Add same place again
        place2, trans2 = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Should return same records
        assert place1.id == place2.id
        assert trans1.id == trans2.id


class TestPlacesDALGetPlaceWithTranslation:
    """Tests for retrieving places with translations."""

    async def test_get_place_with_existing_translation(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test retrieving a place with its translation."""
        # Add place
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Retrieve
        result = await places_dal.get_place_with_translation(sample_place_details_en.place_id, language_en)

        assert result is not None
        place, translation = result
        assert place.provider_id == sample_place_details_en.place_id
        assert translation.name == sample_place_details_en.name
        assert translation.language == language_en

    async def test_get_place_fallback_to_default_language(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test fallback to English when requested language not available."""
        # Add place with English only
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Request Hebrew (not available)
        result = await places_dal.get_place_with_translation(
            sample_place_details_en.place_id, language_he, fallback_language=language_en
        )

        assert result is not None
        place, translation = result
        # Should return English translation as fallback
        assert translation.language == language_en
        assert translation.name == sample_place_details_en.name

    async def test_get_nonexistent_place_returns_none(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that requesting non-existent place returns None."""
        result = await places_dal.get_place_with_translation("nonexistent_place_id", language_en)
        assert result is None

    async def test_get_place_no_fallback_available_returns_none(
        self,
        places_dal: PlacesDAL,
        sample_place_details_he: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test when neither requested nor fallback language available."""
        # Add place with Hebrew only
        await places_dal.add_new_place(sample_place_details_he, language_he)

        # Request Spanish with English fallback (neither available)
        result = await places_dal.get_place_with_translation(
            sample_place_details_he.place_id, LanguageAlpha2("es"), fallback_language=language_en
        )

        # Neither Spanish nor English available
        assert result is None


class TestPlacesDALBulkOperations:
    """Tests for bulk place operations."""

    async def test_add_new_places_bulk_all_new(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test bulk adding all new places."""
        places = [
            PlaceDetails(
                place_id=f"bulk_place_{i}",
                provider=PlaceProvider.GOOGLE,
                name=f"Bulk Place {i}",
                address=f"Address {i}",
                coordinates=Coordinates(latitude=48.0 + i * 0.01, longitude=16.0),
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=500.0,
            )
            for i in range(5)
        ]

        results = await places_dal.add_new_places_bulk(places, language_en)

        assert len(results) == 5
        for place, translation in results:
            assert translation.place_id == place.id
            assert translation.language == language_en

    async def test_add_new_places_bulk_mixed_existing(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test bulk adding with some existing places."""
        # Add one place first
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Bulk add including existing place
        places = [
            sample_place_details_en,  # Already exists with translation
            PlaceDetails(
                place_id="new_place_1",
                provider=PlaceProvider.GOOGLE,
                name="New Place 1",
                address="New Address 1",
                coordinates=Coordinates(latitude=48.1, longitude=16.1),
                category="cafe",
                rating=4.0,
                user_ratings_total=50,
                distance_meters=300.0,
            ),
        ]

        results = await places_dal.add_new_places_bulk(places, language_en)

        # Should only add the new place
        assert len(results) == 1
        assert results[0][0].provider_id == "new_place_1"

    async def test_add_new_places_bulk_new_language_for_existing(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        sample_place_details_he: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test bulk adding new translations for existing places."""
        # Add place with English
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Bulk add same place with Hebrew
        places = [sample_place_details_he]
        results = await places_dal.add_new_places_bulk(places, language_he)

        # Should add Hebrew translation
        assert len(results) == 1
        place, translation = results[0]
        assert translation.language == language_he
        assert translation.name == sample_place_details_he.name

    async def test_add_new_places_bulk_empty_list(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test bulk adding with empty list."""
        results = await places_dal.add_new_places_bulk([], language_en)
        assert results == []


class TestPlacesDALGetMissingTranslations:
    """Tests for finding places without translations."""

    async def test_get_missing_translations_all_missing(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test when no translations exist."""
        result = await places_dal.get_missing_translations(["place_1", "place_2", "place_3"], language_en)

        assert len(result) == 3
        assert set(result) == {"place_1", "place_2", "place_3"}

    async def test_get_missing_translations_some_exist(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test when some translations exist."""
        # Add one place with translation
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Check for missing
        result = await places_dal.get_missing_translations(
            [sample_place_details_en.place_id, "missing_place"], language_en
        )

        assert len(result) == 1
        assert result[0] == "missing_place"

    async def test_get_missing_translations_place_exists_translation_missing(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test when place exists but not in requested language."""
        # Add place with English
        await places_dal.add_new_place(sample_place_details_en, language_en)

        # Check for Hebrew translation
        result = await places_dal.get_missing_translations([sample_place_details_en.place_id], language_he)

        # Place exists but Hebrew translation is missing
        assert len(result) == 1
        assert result[0] == sample_place_details_en.place_id

    async def test_get_missing_translations_empty_list(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test with empty list."""
        result = await places_dal.get_missing_translations([], language_en)
        assert result == []


class TestPlacesDALGetPlaceByGooglePlaceId:
    """Tests for getting a place by Google Place ID."""

    async def test_get_existing_place(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test getting an existing place."""
        # Add a place first
        added, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Retrieve it
        result = await places_dal.get_place_by_provider_id(added.provider_id)

        assert result is not None
        assert result.id == added.id
        assert result.provider_id == added.provider_id

    async def test_get_nonexistent_place(self, places_dal: PlacesDAL):
        """Test getting a non-existent place."""
        result = await places_dal.get_place_by_provider_id("nonexistent_place_id")
        assert result is None


class TestPlacesDALGetPlaceById:
    """Tests for getting a place by internal ID."""

    async def test_get_existing_place_by_id(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test getting an existing place by ID."""
        # Add a place first
        added, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Retrieve it by ID
        result = await places_dal.get_place_by_id(added.id)

        assert result is not None
        assert result.id == added.id
        assert result.provider_id == added.provider_id

    async def test_get_nonexistent_place_by_id(self, places_dal: PlacesDAL):
        """Test getting a non-existent place by ID."""
        result = await places_dal.get_place_by_id(999999)
        assert result is None


class TestPlacesDALGetPlaceWithTranslationById:
    """Tests for getting a place with translation by internal ID."""

    async def test_get_place_with_translation_by_id(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test getting a place with translation by internal ID."""
        # Add a place first
        added_place, added_trans = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Retrieve by internal ID
        result = await places_dal.get_place_with_translation_by_id(added_place.id, language_en)

        assert result is not None
        place, translation = result
        assert place.id == added_place.id
        assert place.provider_id == added_place.provider_id
        assert translation.id == added_trans.id
        assert translation.language == language_en

    async def test_get_place_with_translation_by_id_fallback(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test fallback to default language when requested language not available."""
        # Add place with English only
        added_place, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Request Hebrew (not available), should fallback to English
        result = await places_dal.get_place_with_translation_by_id(
            added_place.id, language_he, fallback_language=language_en
        )

        assert result is not None
        place, translation = result
        assert place.id == added_place.id
        assert translation.language == language_en

    async def test_get_place_with_translation_by_id_not_found(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test getting a non-existent place by ID returns None."""
        result = await places_dal.get_place_with_translation_by_id(999999, language_en)
        assert result is None

    async def test_get_place_with_translation_by_id_no_translation(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test when place exists but no translation for requested language."""
        # Add place with English only
        added_place, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        # Request Hebrew with French fallback (neither available)
        result = await places_dal.get_place_with_translation_by_id(
            added_place.id, language_he, fallback_language=LanguageAlpha2("fr")
        )

        assert result is None


class TestPlacesDALAddTranslationForPlace:
    """Tests for adding a translation with explicit name and address."""

    async def test_add_translation_for_existing_place(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test adding a translation for an existing place with explicit values."""
        place, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        translation = await places_dal.add_translation_for_place(
            place.id,
            language_he,
            "מסעדה",
            "כתובת בדיקה",
        )

        assert translation is not None
        assert isinstance(translation, PlaceTranslationsTable)
        assert translation.place_id == place.id
        assert translation.language == language_he
        assert translation.name == "מסעדה"
        assert translation.address == "כתובת בדיקה"

    async def test_returns_existing_when_translation_already_exists(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that calling add_translation_for_place with a duplicate (place_id, language)
        returns the existing translation instead of raising IntegrityError.
        This covers the race condition where concurrent requests both pass the
        'translation not found' check and try to INSERT the same row."""
        place, original = await places_dal.add_new_place(sample_place_details_en, language_en)

        result = await places_dal.add_translation_for_place(
            place.id,
            language_en,
            "Different Name",
            "Different Address",
        )

        assert result.id == original.id
        assert result.name == original.name
        assert result.address == original.address

    async def test_session_usable_after_duplicate_insert(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that the session remains usable after a duplicate is handled.
        This verifies the IntegrityError rollback doesn't corrupt the session."""
        place, _ = await places_dal.add_new_place(sample_place_details_en, language_en)

        await places_dal.add_translation_for_place(
            place.id,
            language_en,
            "Different Name",
            "Different Address",
        )

        fetched = await places_dal.get_place_by_id(place.id)
        assert fetched is not None
        assert fetched.id == place.id


class TestPlacesDALGetAnyTranslation:
    """Tests for getting any available translation for a place."""

    async def test_get_any_translation_returns_existing(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that get_any_translation returns an existing translation."""
        place, expected_translation = await places_dal.add_new_place(sample_place_details_en, language_en)

        result = await places_dal.get_any_translation_for_place(place.id)

        assert result is not None
        assert result.id == expected_translation.id
        assert result.place_id == place.id
        assert result.language == language_en

    async def test_get_any_translation_nonexistent_place_returns_none(
        self,
        places_dal: PlacesDAL,
    ):
        """Test that get_any_translation returns None for non-existent place."""
        result = await places_dal.get_any_translation_for_place(999999)
        assert result is None


class TestPlacesDALHasTranslation:
    """Tests for checking if translation exists."""

    async def test_has_translation_returns_true(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
    ):
        """Test that has_translation returns True when translation exists."""
        await places_dal.add_new_place(sample_place_details_en, language_en)

        result = await places_dal.has_translation(sample_place_details_en.place_id, language_en)
        assert result is True

    async def test_has_translation_returns_false_for_missing_language(
        self,
        places_dal: PlacesDAL,
        sample_place_details_en: PlaceDetails,
        language_en: LanguageAlpha2,
        language_he: LanguageAlpha2,
    ):
        """Test that has_translation returns False when language doesn't exist."""
        await places_dal.add_new_place(sample_place_details_en, language_en)

        result = await places_dal.has_translation(sample_place_details_en.place_id, language_he)
        assert result is False

    async def test_has_translation_returns_false_for_nonexistent_place(
        self,
        places_dal: PlacesDAL,
        language_en: LanguageAlpha2,
    ):
        """Test that has_translation returns False for non-existent place."""
        result = await places_dal.has_translation("nonexistent_place_id", language_en)
        assert result is False
