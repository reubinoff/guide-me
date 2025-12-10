import logfire
from fastapi import APIRouter, Depends

from service.db.service_dal import service_dal_depends
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import PlaceNotFoundError, UserNotFoundError

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
)


@gen_ai_router.post("/place-details")
async def get_place_details(
    request: PlaceDetailsAiRequest,
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
) -> PlaceDetailsAiResponse:
    logfire.info("Getting place details", user_email=current_user.email, google_place_id=request.google_place_id)

    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    if user is None:
        raise UserNotFoundError(current_user.user_id)

    # Get place with translation in user's preferred language
    place_with_translation = await service_dal.places_dal.get_place_with_translation(
        request.google_place_id,
        user.preferred_language,
    )
    if place_with_translation is None:
        raise PlaceNotFoundError(request.google_place_id)

    place, translation = place_with_translation

    result = await service_dal.gen_ai_dal.get_result_by_place_id(place.id, user.preferred_language)
    if result is not None:
        logfire.info(
            "Returning cached place details", user_email=current_user.email, google_place_id=request.google_place_id
        )
        return PlaceDetailsAiResponse(
            summary=result.summary,
            highlights=result.highlights,
        )
    logfire.info("Generating new place details", user_email=current_user.email, google_place_id=request.google_place_id)
    res = await GenAiAgentGuide(service_dal).get_place_details(place, translation, user.preferred_language)
    await service_dal.places_history_dal.add_new_place(current_user.email, place.id)
    return res
