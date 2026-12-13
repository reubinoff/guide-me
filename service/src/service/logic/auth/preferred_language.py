from __future__ import annotations

from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import ServiceDAL
from service.models.auth import JWTPayload


async def resolve_preferred_language(
    service_dal: ServiceDAL,
    current_user: JWTPayload,
) -> LanguageAlpha2:
    """Prefer the saved user preference over a stale JWT claim."""
    default = get_config().google_maps.default_language
    if current_user.user_id:
        user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
        if user and user.preferred_language:
            return user.preferred_language
    if current_user.preferred_language is not None:
        return current_user.preferred_language
    return default
