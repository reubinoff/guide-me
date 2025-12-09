from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.users import UsersTable
from service.models.auth import GoogleUserInfo


class UsersDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_user(self, user_info: GoogleUserInfo) -> UsersTable:
        existing_user = await self.get_user_by_email(user_info.email)
        if existing_user:
            # Update existing user
            existing_user.name = user_info.name
            existing_user.picture = user_info.picture
            self.session.add(existing_user)
        else:
            # Create new user
            user = UsersTable(
                email=user_info.email,
                name=user_info.name,
                picture=user_info.picture,
                google_id=user_info.google_id,
            )
            self.session.add(user)
            existing_user = user
        await self.session.commit()
        return existing_user

    async def get_user_by_email(self, email: str) -> UsersTable | None:
        result = await self.session.exec(select(UsersTable).where(UsersTable.email == email))
        return result.first()

    async def get_user_by_id(self, user_id: int) -> UsersTable | None:
        result = await self.session.exec(select(UsersTable).where(UsersTable.id == user_id))
        return result.first()
