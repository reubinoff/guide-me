from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.gwn_ai_dal import GenAiDAL
from service.db.places_dal import PlacesDAL
from service.db.places_history_dal import PlacesHistoryDAL
from service.db.refresh_tokens_dal import RefreshTokensDAL
from service.db.users_dal import UsersDAL
from service.utils.init_db import get_async_session


class ServiceDAL:
    def __init__(self, session: AsyncSession) -> None:
        self._session: AsyncSession = session
        self.users_dal = UsersDAL(session)
        self.places_history_dal = PlacesHistoryDAL(session)
        self.places_dal = PlacesDAL(session)
        self.refresh_tokens_dal = RefreshTokensDAL(session)
        self.gen_ai_dal = GenAiDAL(session)


async def get_service_dal() -> AsyncGenerator[ServiceDAL]:
    async with get_async_session(get_config().db) as async_session:
        yield ServiceDAL(async_session)
        await async_session.commit()


service_dal_depends = Annotated[ServiceDAL, Depends(get_service_dal, use_cache=False)]
