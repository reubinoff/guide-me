from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel import col, select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.users import UsersTable
from service.models.auth import GoogleUserInfo
from service.models.exceptions import UserNotFoundError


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
        user = result.first()
        if user:
            user.preferred_language = LanguageAlpha2(user.preferred_language)
        return user

    async def get_user_by_id(self, user_id: int) -> UsersTable | None:
        result = await self.session.exec(select(UsersTable).where(UsersTable.id == user_id))
        user = result.first()
        if user:
            user.preferred_language = LanguageAlpha2(user.preferred_language)
        return user

    async def get_or_raise_user_by_id(self, user_id: int) -> UsersTable:
        user = await self.get_user_by_id(user_id)
        if not user:
            raise UserNotFoundError(user_id)
        return user

    async def update_user_preferred_language(
        self, user_id: int, preferred_language: LanguageAlpha2
    ) -> UsersTable | None:
        update_query = (
            update(UsersTable).where(col(UsersTable.id) == user_id).values(preferred_language=preferred_language)
        )
        result = await self.session.exec(update_query)
        await self.session.commit()
        total_updated = result.rowcount
        if total_updated != 1:
            raise UserNotFoundError(user_id)
        return await self.get_user_by_id(user_id)
