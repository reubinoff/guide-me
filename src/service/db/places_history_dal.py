from collections.abc import Sequence
from datetime import datetime

from sqlmodel import and_, desc, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.places_history import PlacesHistoryTable
from service.db.tables.users import UsersTable
from service.models.exceptions import UserNotFoundError


class PlacesHistoryDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_new_place(self, email: str, place_id: str) -> None:
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        user = result.first()

        if user is None:
            raise UserNotFoundError(f"User with email {email} not found")

        place_history = PlacesHistoryTable(
            user_id=user.id,
            google_place_id=place_id,
        )
        self.session.add(place_history)
        await self.session.commit()

    async def get_users_by_google_place_id(self, place_id: str, count: int) -> Sequence[UsersTable]:
        query = (
            select(UsersTable)
            .join(PlacesHistoryTable)
            .where(PlacesHistoryTable.google_place_id == place_id)
            .order_by(desc(PlacesHistoryTable.created_at))  # type: ignore[arg-type]
            .limit(count)
        )
        result = await self.session.exec(query)
        return result.all()

    async def get_places_by_user(self, email: str, since: datetime, count: int) -> Sequence[PlacesHistoryTable]:
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        user = result.first()

        if user is None:
            return []

        query = (
            select(PlacesHistoryTable)
            .where(PlacesHistoryTable.user_id == user.id)
            .where(and_(PlacesHistoryTable.created_at is not None, PlacesHistoryTable.created_at >= since))  # type: ignore[unsupported-operator]
            .order_by(desc(PlacesHistoryTable.created_at))
            .limit(count)
        )
        result = await self.session.exec(query)
        return result.all()
