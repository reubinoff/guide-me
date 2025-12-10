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
from service.models.exceptions import PlaceNotFoundError, UserNotFoundError


@dataclasses.dataclass
class PlacesHistoryResult:
    places_history: PlacesHistoryTable
    place: PlacesTable
    translation: PlaceTranslationsTable | None = None


class PlacesHistoryDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_new_place(self, email: str, place_id: int) -> PlacesHistoryTable:
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        user = result.first()

        if user is None:
            raise UserNotFoundError(email)

        place = await self.session.exec(select(PlacesTable).where(PlacesTable.id == place_id))
        place = place.first()

        if place is None:
            raise PlaceNotFoundError(place_id)

        place_history = PlacesHistoryTable(user_id=user.id, place_id=place_id)
        self.session.add(place_history)
        await self.session.commit()
        return place_history

    async def get_users_by_google_place_id(self, google_place_id: str, count: int) -> Sequence[UsersTable]:
        query = (
            select(UsersTable)
            .join(PlacesHistoryTable)
            .join(PlacesTable)
            .where(PlacesTable.google_place_id == google_place_id)
            .order_by(desc(PlacesHistoryTable.created_at))  # type: ignore[arg-type]
            .limit(count)
        )
        result = await self.session.exec(query)
        return result.all()

    async def get_places_by_user(
        self,
        email: str,
        since: datetime,
        count: int,
        language: LanguageAlpha2,
        fallback_language: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> Sequence[PlacesHistoryResult]:
        """
        Get places history for a user with translations.

        Args:
            email: User's email
            since: Filter places since this datetime
            count: Maximum number of results
            language: Preferred language for translations
            fallback_language: Fallback language if preferred not available

        Returns:
            Sequence of PlacesHistoryResult with translations
        """
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        user = result.first()

        if user is None:
            return []

        # First, get places history with places
        query = (
            select(PlacesHistoryTable, PlacesTable)
            .outerjoin(PlacesTable)
            .where(PlacesHistoryTable.user_id == user.id)
            .where(and_(PlacesHistoryTable.created_at is not None, PlacesHistoryTable.created_at >= since))  # type: ignore[unsupported-operator]
            .order_by(desc(PlacesHistoryTable.created_at))
            .limit(count)
        )
        result = await self.session.exec(query)
        history_results = result.all()

        if not history_results:
            return []

        # Get place IDs for translation lookup
        place_ids = [p.id for _, p in history_results if p is not None]

        # Fetch translations for preferred language
        translations_map: dict[int, PlaceTranslationsTable] = {}
        if place_ids:
            translations_result = await self.session.exec(
                select(PlaceTranslationsTable).where(
                    PlaceTranslationsTable.place_id.in_(place_ids),  # type: ignore[attr-defined]
                    PlaceTranslationsTable.language == language,
                )
            )
            for trans in translations_result.all():
                translations_map[trans.place_id] = trans

            # For places without preferred language translation, try fallback
            missing_place_ids = [pid for pid in place_ids if pid not in translations_map]
            if missing_place_ids and language != fallback_language:
                fallback_result = await self.session.exec(
                    select(PlaceTranslationsTable).where(
                        PlaceTranslationsTable.place_id.in_(missing_place_ids),  # type: ignore[attr-defined]
                        PlaceTranslationsTable.language == fallback_language,
                    )
                )
                for trans in fallback_result.all():
                    if trans.place_id not in translations_map:
                        translations_map[trans.place_id] = trans

        return [
            PlacesHistoryResult(
                places_history=ph,
                place=p,
                translation=translations_map.get(p.id) if p else None,
            )
            for ph, p in history_results
        ]
