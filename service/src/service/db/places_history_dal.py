from collections.abc import Sequence
from datetime import datetime

from pydantic import dataclasses
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel import and_, desc, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.tables import PlacesTable
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places_history import PlacesHistoryTable
from service.db.tables.users import UsersTable
from service.models.exceptions import PlaceNotFoundError
from service.models.location import PlaceProvider

MAX_PLACES_HISTORY_COUNT = 20


@dataclasses.dataclass
class PlacesHistoryResult:
    places_history: PlacesHistoryTable
    place: PlacesTable
    translation: PlaceTranslationsTable | None = None


class PlacesHistoryDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _fetch_translations_for_places(
        self,
        place_ids: list[int],
        language: LanguageAlpha2,
        fallback_language: LanguageAlpha2,
        limit: int = MAX_PLACES_HISTORY_COUNT,
    ) -> dict[int, PlaceTranslationsTable]:
        translations_map: dict[int, PlaceTranslationsTable] = {}
        if not place_ids:
            return translations_map

        # Step 1: Fetch translations for preferred language
        translations_result = await self.session.exec(
            select(PlaceTranslationsTable)
            .where(
                PlaceTranslationsTable.place_id.in_(place_ids),  # type: ignore[attr-defined]
                PlaceTranslationsTable.language == language,
            )
            .limit(limit)
            .order_by(desc(PlaceTranslationsTable.created_at))
        )
        for trans in translations_result.all():
            translations_map[trans.place_id] = trans

        # Step 2: For places without preferred language, try fallback
        missing_place_ids = [pid for pid in place_ids if pid not in translations_map]
        if missing_place_ids and language != fallback_language:
            fallback_result = await self.session.exec(
                select(PlaceTranslationsTable)
                .where(
                    PlaceTranslationsTable.place_id.in_(missing_place_ids),  # type: ignore[attr-defined]
                    PlaceTranslationsTable.language == fallback_language,
                )
                .limit(limit)
                .order_by(desc(PlaceTranslationsTable.created_at))
            )
            for trans in fallback_result.all():
                if trans.place_id not in translations_map:
                    translations_map[trans.place_id] = trans

        # Step 3: For places still without translation, get ANY available translation
        still_missing_place_ids = [pid for pid in place_ids if pid not in translations_map]
        if still_missing_place_ids:
            any_translation_result = await self.session.exec(
                select(PlaceTranslationsTable)
                .where(
                    PlaceTranslationsTable.place_id.in_(still_missing_place_ids),  # type: ignore[attr-defined]
                )
                .limit(limit)
                .order_by(desc(PlaceTranslationsTable.created_at))
            )
            for trans in any_translation_result.all():
                if trans.place_id not in translations_map:
                    translations_map[trans.place_id] = trans

        return translations_map

    async def add_new_place(self, user_id: int, place_id: int) -> PlacesHistoryTable:
        place = await self.session.exec(select(PlacesTable).where(PlacesTable.id == place_id))
        place = place.first()

        if place is None:
            raise PlaceNotFoundError(place_id)

        place_history = PlacesHistoryTable(user_id=user_id, place_id=place_id)
        self.session.add(place_history)
        await self.session.commit()
        return place_history

    async def get_users_by_provider_id(
        self,
        provider_id: str,
        count: int,
        provider: PlaceProvider = PlaceProvider.GOOGLE,
    ) -> Sequence[UsersTable]:
        """Get users who have visited a place by provider ID."""
        query = (
            select(UsersTable)
            .join(PlacesHistoryTable)
            .join(PlacesTable)
            .where(
                PlacesTable.provider_id == provider_id,
                PlacesTable.provider == provider,
            )
            .order_by(desc(PlacesHistoryTable.created_at))
            .limit(count)
        )
        result = await self.session.exec(query)
        return result.all()

    # Backward compatibility alias
    async def get_users_by_google_place_id(self, google_place_id: str, count: int) -> Sequence[UsersTable]:
        """Get users by Google Place ID (backward compatibility)."""
        return await self.get_users_by_provider_id(google_place_id, count, PlaceProvider.GOOGLE)

    async def get_places_by_user(
        self,
        user_id: int,
        since: datetime,
        count: int,
        language: LanguageAlpha2,
        fallback_language: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> Sequence[PlacesHistoryResult]:
        base_query = (
            select(PlacesHistoryTable, PlacesTable)
            .outerjoin(PlacesTable)
            .where(PlacesHistoryTable.user_id == user_id)
            .where(and_(PlacesHistoryTable.created_at is not None, PlacesHistoryTable.created_at >= since))  # type: ignore[unsupported-operator]
            .order_by(desc(PlacesHistoryTable.created_at))
        )
        # Apply a generous limit at the SQL level to avoid loading the full history table.
        # We fetch more than `count` to allow for deduplication by place_id in Python.
        sql_limit = max(count * 5, MAX_PLACES_HISTORY_COUNT)
        result = await self.session.exec(base_query.limit(sql_limit))
        history_results = result.all()

        if not history_results:
            return []

        # Deduplicate by place_id, keeping the most recent history entry for each place
        seen_place_ids: set[int] = set()
        unique_history: list[tuple[PlacesHistoryTable, PlacesTable]] = []
        for ph, p in history_results:
            if p is not None and p.id not in seen_place_ids:
                seen_place_ids.add(p.id)
                unique_history.append((ph, p))
                if len(unique_history) >= count:
                    break

        if not unique_history:
            return []

        # Get place IDs for translation lookup
        place_ids = [p.id for _, p in unique_history]

        # Fetch translations with fallback logic
        translations_map = await self._fetch_translations_for_places(place_ids, language, fallback_language)

        return [
            PlacesHistoryResult(
                places_history=ph,
                place=p,
                translation=translations_map.get(p.id) if p else None,
            )
            for ph, p in unique_history
        ]
