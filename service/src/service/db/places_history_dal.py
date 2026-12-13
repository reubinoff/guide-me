from collections.abc import Sequence
from datetime import datetime
from typing import Any

from pydantic import dataclasses
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlalchemy import func
from sqlmodel import col, desc, select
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
                col(PlaceTranslationsTable.place_id).in_(place_ids),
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
                    col(PlaceTranslationsTable.place_id).in_(missing_place_ids),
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
                    col(PlaceTranslationsTable.place_id).in_(still_missing_place_ids),
                )
                .limit(limit)
                .order_by(desc(PlaceTranslationsTable.created_at))
            )
            for trans in any_translation_result.all():
                if trans.place_id not in translations_map:
                    translations_map[trans.place_id] = trans

        return translations_map

    async def add_new_place(self, user_id: int, place_id: int) -> PlacesHistoryTable:
        result = await self.session.exec(select(PlacesTable).where(PlacesTable.id == place_id))

        if result.first() is None:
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
        # Distinct venues first (window), then limit — many visits to A must not hide B.
        history_id: Any = col(PlacesHistoryTable.id).label("history_id")
        place_id: Any = col(PlacesHistoryTable.place_id).label("place_id")
        visited_at: Any = col(PlacesHistoryTable.created_at).label("visited_at")
        ranked = (
            select(
                history_id,
                place_id,
                visited_at,
                func.row_number()
                .over(
                    partition_by=col(PlacesHistoryTable.place_id),
                    order_by=desc(col(PlacesHistoryTable.created_at)),
                )
                .label("rn"),
            )
            .where(PlacesHistoryTable.user_id == user_id)
            .where(col(PlacesHistoryTable.created_at) >= since)
            .subquery()
        )
        query = (
            select(PlacesHistoryTable, PlacesTable)
            .join(ranked, col(PlacesHistoryTable.id) == ranked.c.history_id)
            .join(PlacesTable, col(PlacesTable.id) == ranked.c.place_id)
            .where(ranked.c.rn == 1)
            .order_by(desc(ranked.c.visited_at))
            .limit(count)
        )
        result = await self.session.exec(query)
        unique_history = list(result.all())
        if not unique_history:
            return []

        place_ids = [p.id for _, p in unique_history]
        translations_map = await self._fetch_translations_for_places(place_ids, language, fallback_language)
        return [
            PlacesHistoryResult(
                places_history=ph,
                place=p,
                translation=translations_map.get(p.id) if p else None,
            )
            for ph, p in unique_history
        ]
