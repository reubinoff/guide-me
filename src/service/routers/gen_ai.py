from fastapi import APIRouter

from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
)


@gen_ai_router.post("/place-details")
async def get_place_details(request: PlaceDetailsAiRequest) -> PlaceDetailsAiResponse:
    return await GenAiAgentGuide().get_place_details(request)
