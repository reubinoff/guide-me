from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.users import UsersTable


class UsersDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_by_email(self, email: str) -> UsersTable | None:
        return await self.session.exec(select(UsersTable).where(UsersTable.email == email)).first()
