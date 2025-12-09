from collections.abc import Sequence
from datetime import datetime

from pydantic import dataclasses
from sqlmodel import and_, desc, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables import PlacesTable
from service.db.tables.places_history import PlacesHistoryTable
from service.db.tables.users import UsersTable
from service.models.exceptions import PlaceNotFoundError, UserNotFoundError


@dataclasses.dataclass
class PlacesHistoryResult:
    places_history: PlacesHistoryTable
    place: PlacesTable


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

    async def get_places_by_user(self, email: str, since: datetime, count: int) -> Sequence[PlacesHistoryResult]:
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        user = result.first()

        if user is None:
            return []

        query = (
            select(PlacesHistoryTable, PlacesTable)
            .outerjoin(PlacesTable)
            .where(PlacesHistoryTable.user_id == user.id)
            .where(and_(PlacesHistoryTable.created_at is not None, PlacesHistoryTable.created_at >= since))  # type: ignore[unsupported-operator]
            .order_by(desc(PlacesHistoryTable.created_at))
            .limit(count)
        )
        result = await self.session.exec(query)
        return [PlacesHistoryResult(places_history=ph, place=p) for ph, p in result.all()]
