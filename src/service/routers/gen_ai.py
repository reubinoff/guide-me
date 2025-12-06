from fastapi import APIRouter, Depends

from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
)


@gen_ai_router.post("/place-details")
async def get_place_details(
    request: PlaceDetailsAiRequest,
    current_user: JWTPayload = Depends(get_current_user),
) -> PlaceDetailsAiResponse:
    return await GenAiAgentGuide().get_place_details(request)
