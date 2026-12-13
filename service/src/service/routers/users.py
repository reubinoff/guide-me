from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic_extra_types.language_code import LanguageAlpha2

from service.db.service_dal import ServiceDAL, get_service_dal
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import UserNotFoundError
from service.models.users import UserInfoResponse

users_router = APIRouter(prefix="/users", tags=["users"])


@users_router.get("/get-user-info", response_model=UserInfoResponse)
async def get_user_info(
    current_user: JWTPayload = Depends(get_current_user),
    service_dal: ServiceDAL = Depends(get_service_dal),
) -> UserInfoResponse:
    user = await service_dal.users_dal.get_user_by_email(current_user.email)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserInfoResponse(
        email=user.email,
        name=user.name,
        picture=user.picture,
        google_id=user.google_id,
        preferred_language=user.preferred_language,
    )


@users_router.put("/update-preferred-language", response_model=UserInfoResponse)
async def update_preferred_language(
    preferred_language: LanguageAlpha2 = Body(..., description="Preferred language"),
    current_user: JWTPayload = Depends(get_current_user),
    service_dal: ServiceDAL = Depends(get_service_dal),
) -> UserInfoResponse:
    if not current_user.user_id:
        raise UserNotFoundError(current_user.email)
    await service_dal.users_dal.update_user_preferred_language(current_user.user_id, preferred_language)
    return await get_user_info(current_user, service_dal)
