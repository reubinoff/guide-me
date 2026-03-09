from collections.abc import Sequence

import logfire
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places import PlacesTable
from service.models.location import PlaceDetails, PlaceProvider


class PlacesDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    # ==================== CREATE OPERATIONS ====================

    async def add_new_place(
        self,
        place: PlaceDetails,
        language: LanguageAlpha2,
    ) -> tuple[PlacesTable, PlaceTranslationsTable]:
        # Check if place exists (by provider_id and provider)
        existing_place = await self.get_place_by_provider_id(place.place_id, place.provider)

        if existing_place:
            # Place exists, check if translation exists
            existing_translation = await self.get_translation(existing_place.id, language)
            if existing_translation:
                return existing_place, existing_translation

            # Add new translation for existing place
            translation = await self._add_translation(existing_place.id, place, language)
            await self.session.commit()
            return existing_place, translation

        # Create new place
        place_db = PlacesTable(
            provider_id=place.place_id,
            provider=place.provider,
            latitude=place.coordinates.latitude,
            longitude=place.coordinates.longitude,
            thumbnail_url=place.thumbnail_url,
        )
        self.session.add(place_db)
        await self.session.flush()  # Get the ID without committing

        # Create translation
        translation = await self._add_translation(place_db.id, place, language)

        await self.session.commit()
        return place_db, translation

    async def _add_translation(
        self,
        place_id: int,
        place: PlaceDetails,
        language: LanguageAlpha2,
    ) -> PlaceTranslationsTable:
        """Add a translation for an existing place."""
        translation = PlaceTranslationsTable(
            place_id=place_id,
            language=language,
            name=place.name,
            address=place.address,
        )
        self.session.add(translation)
        return translation

    async def add_new_places_bulk(
        self,
        places: list[PlaceDetails],
        language: LanguageAlpha2,
    ) -> Sequence[tuple[PlacesTable, PlaceTranslationsTable]]:
        if not places:
            return []

        # Get all provider_ids (grouped by provider for proper lookup)
        provider_ids = [p.place_id for p in places]

        # Fetch existing places (for now, query all and filter in memory)
        existing_places = await self.get_places_by_provider_ids(provider_ids)
        existing_place_map = {(p.provider_id, p.provider): p for p in existing_places}

        # Fetch existing translations for this language
        existing_place_ids = [p.id for p in existing_places]
        existing_translations = await self._get_translations_for_places(existing_place_ids, language)
        places_with_translation = {t.place_id for t in existing_translations}

        results: list[tuple[PlacesTable, PlaceTranslationsTable]] = []

        for place in places:
            existing_place = existing_place_map.get((place.place_id, place.provider))

            if existing_place:
                # Place exists
                if existing_place.id in places_with_translation:
                    # Translation already exists, skip
                    continue
                # Add translation for existing place
                translation = PlaceTranslationsTable(
                    place_id=existing_place.id,
                    language=language,
                    name=place.name,
                    address=place.address,
                )
                self.session.add(translation)
                results.append((existing_place, translation))
            else:
                # Create new place
                place_db = PlacesTable(
                    provider_id=place.place_id,
                    provider=place.provider,
                    latitude=place.coordinates.latitude,
                    longitude=place.coordinates.longitude,
                    thumbnail_url=place.thumbnail_url,
                )
                self.session.add(place_db)
                await self.session.flush()  # Get the ID

                # Create translation
                translation = PlaceTranslationsTable(
                    place_id=place_db.id,
                    language=language,
                    name=place.name,
                    address=place.address,
                )
                self.session.add(translation)
                results.append((place_db, translation))

                # Update map for subsequent iterations
                existing_place_map[(place.place_id, place.provider)] = place_db

        await self.session.commit()
        return results

    # ==================== READ OPERATIONS ====================

    async def get_place_by_provider_id(
        self,
        provider_id: str,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
    ) -> PlacesTable | None:
        """Get place by provider ID and provider type."""
        result = await self.session.exec(
            select(PlacesTable).where(
                PlacesTable.provider_id == provider_id,
                PlacesTable.provider == provider,
            )
        )
        return result.first()

    async def get_place_with_translation(
        self,
        provider_id: str,
        language: LanguageAlpha2,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
        fallback_language: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> tuple[PlacesTable, PlaceTranslationsTable] | None:
        # First, try to get with preferred language
        result = await self._get_place_with_specific_language(provider_id, language, provider)

        if result:
            return result

        # Fallback to default language if different from requested
        if language != fallback_language:
            result = await self._get_place_with_specific_language(provider_id, fallback_language, provider)

        return result

    async def _get_place_with_specific_language(
        self,
        provider_id: str,
        language: LanguageAlpha2,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
    ) -> tuple[PlacesTable, PlaceTranslationsTable] | None:
        """Get place with translation in specific language."""
        statement = (
            select(PlacesTable, PlaceTranslationsTable)
            .join(PlaceTranslationsTable)
            .where(
                PlacesTable.provider_id == provider_id,
                PlacesTable.provider == provider,
                PlaceTranslationsTable.language == language,
            )
        )
        result = await self.session.exec(statement)
        return result.first()

    async def get_translation(
        self,
        place_id: int,
        language: LanguageAlpha2,
    ) -> PlaceTranslationsTable | None:
        """Get translation for a place in specific language."""
        result = await self.session.exec(
            select(PlaceTranslationsTable).where(
                PlaceTranslationsTable.place_id == place_id,
                PlaceTranslationsTable.language == language,
            )
        )
        return result.first()

    async def _get_translations_for_places(
        self,
        place_ids: list[int],
        language: LanguageAlpha2,
    ) -> Sequence[PlaceTranslationsTable]:
        """Get translations for multiple places in specific language."""
        if not place_ids:
            return []
        result = await self.session.exec(
            select(PlaceTranslationsTable).where(
                col(PlaceTranslationsTable.place_id).in_(place_ids),
                PlaceTranslationsTable.language == language,
            )
        )
        return result.all()

    async def get_place_by_id(self, place_id: int) -> PlacesTable | None:
        """Get place by internal ID."""
        result = await self.session.exec(select(PlacesTable).where(PlacesTable.id == place_id))
        return result.first()

    async def get_place_with_translation_by_id(
        self,
        place_id: int,
        language: LanguageAlpha2,
        fallback_language: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> tuple[PlacesTable, PlaceTranslationsTable] | None:
        """Get place with translation by internal ID."""
        # First, try to get with preferred language
        result = await self._get_place_by_id_with_specific_language(place_id, language)

        if result:
            return result

        # Fallback to default language if different from requested
        if language != fallback_language:
            result = await self._get_place_by_id_with_specific_language(place_id, fallback_language)

        return result

    async def _get_place_by_id_with_specific_language(
        self,
        place_id: int,
        language: LanguageAlpha2,
    ) -> tuple[PlacesTable, PlaceTranslationsTable] | None:
        """Get place with translation by internal ID in specific language."""
        statement = (
            select(PlacesTable, PlaceTranslationsTable)
            .join(PlaceTranslationsTable)
            .where(
                PlacesTable.id == place_id,
                PlaceTranslationsTable.language == language,
            )
        )
        result = await self.session.exec(statement)
        return result.first()

    async def get_places_by_provider_ids(
        self,
        provider_ids: list[str],
    ) -> Sequence[PlacesTable]:
        """Get multiple places by provider IDs (any provider)."""
        if not provider_ids:
            return []
        result = await self.session.exec(select(PlacesTable).where(col(PlacesTable.provider_id).in_(provider_ids)))
        return result.all()

    async def add_translation_for_place(
        self,
        place_id: int,
        language: LanguageAlpha2,
        name: str,
        address: str,
    ) -> PlaceTranslationsTable:
        """Create a translation for an existing place, returning existing one on conflict."""
        existing = await self.get_translation(place_id, language)
        if existing is not None:
            return existing

        translation = PlaceTranslationsTable(
            place_id=place_id,
            language=language,
            name=name,
            address=address,
        )
        self.session.add(translation)
        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            logfire.info(
                "Translation already exists (concurrent insert), returning existing",
                place_id=place_id,
                language=str(language),
            )
            existing = await self.get_translation(place_id, language)
            if existing is not None:
                return existing
            raise
        return translation

    async def get_any_translation_for_place(
        self,
        place_id: int,
    ) -> PlaceTranslationsTable | None:
        """Get any available translation for a place (last resort fallback)."""
        result = await self.session.exec(
            select(PlaceTranslationsTable)
            .where(
                PlaceTranslationsTable.place_id == place_id,
            )
            .limit(1)
        )
        return result.first()

    # ==================== UTILITY OPERATIONS ====================

    async def has_translation(
        self,
        provider_id: str,
        language: LanguageAlpha2,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
    ) -> bool:
        """Check if a place has a translation in the specified language."""
        result = await self._get_place_with_specific_language(provider_id, language, provider)
        return result is not None

    async def get_missing_translations(
        self,
        provider_ids: list[str],
        language: LanguageAlpha2,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
    ) -> list[str]:
        """
        Get provider IDs that don't have translations in the specified language.

        Returns place IDs that either:
        - Don't exist in the database at all
        - Exist but don't have a translation in the requested language
        """
        if not provider_ids:
            return []

        # Query places that have translations in the specified language
        statement = (
            select(PlacesTable.provider_id)
            .join(PlaceTranslationsTable)
            .where(
                col(PlacesTable.provider_id).in_(provider_ids),
                PlacesTable.provider == provider,
                PlaceTranslationsTable.language == language,
            )
        )
        result = await self.session.exec(statement)
        existing_with_translation = set(result.all())

        return [place_id for place_id in provider_ids if place_id not in existing_with_translation]

    # ==================== BACKWARD COMPATIBILITY ====================
    # These methods are kept for backward compatibility during transition

    async def get_place_by_google_place_id(
        self,
        google_place_id: str,
    ) -> PlacesTable | None:
        """Get place by Google Place ID (backward compatibility)."""
        return await self.get_place_by_provider_id(google_place_id, PlaceProvider.GOOGLE)

    async def get_places_by_google_place_ids(
        self,
        google_place_ids: list[str],
    ) -> Sequence[PlacesTable]:
        """Get multiple places by Google Place IDs (backward compatibility)."""
        if not google_place_ids:
            return []
        result = await self.session.exec(
            select(PlacesTable).where(
                col(PlacesTable.provider_id).in_(google_place_ids),
                PlacesTable.provider == PlaceProvider.GOOGLE,
            )
        )
        return result.all()
