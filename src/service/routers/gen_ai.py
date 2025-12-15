from collections.abc import AsyncGenerator

import logfire
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import ServiceDAL, service_dal_depends
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places import PlacesTable
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest
from service.logic.places.places_client import PlacesClient
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import PlaceNotFoundError, UserNotFoundError
from service.models.location import Coordinates, PlaceDetails

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
)


async def _acquire_place_with_translation(
    google_place_id: str,
    language: LanguageAlpha2,
    service_dal: ServiceDAL,
) -> tuple[PlacesTable, PlaceTranslationsTable]:
    place_with_translation = await service_dal.places_dal.get_place_with_translation(
        google_place_id,
        language,
    )

    if place_with_translation is not None:
        return place_with_translation

    place = await service_dal.places_dal.get_place_by_google_place_id(google_place_id)
    if place is None:
        raise PlaceNotFoundError(google_place_id)

    logfire.info(
        "Place exists but translation missing, fetching from Google API",
        google_place_id=google_place_id,
        language=str(language),
    )
    places_client = PlacesClient(api_key=get_config().google_maps.maps_api_key)

    google_place_data = await places_client.get_place_details(
        place_id=f"places/{google_place_id}",
        fields=["id", "displayName", "formattedAddress"],
        language_code=language,
    )

    display_name = google_place_data.get("displayName", {})
    name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else "Unknown"
    address = google_place_data.get("formattedAddress", "")

    place_details = PlaceDetails(
        place_id=google_place_id,
        name=name,
        category="",
        coordinates=Coordinates(latitude=place.latitude, longitude=place.longitude),
        address=address,
        distance_meters=0,
        thumbnail_url=place.thumbnail_url,
    )

    return await service_dal.places_dal.add_new_place(place_details, language)


async def _generate_place_details(
    place: PlacesTable,
    translation: PlaceTranslationsTable,
    language: LanguageAlpha2,
    user_email: str,
    google_place_id: str,
    service_dal: ServiceDAL,
) -> AsyncGenerator[str]:
    result = await service_dal.gen_ai_dal.get_result_by_place_id(place.id, language)
    if result is not None:
        logfire.info(
            "Returning cached place details",
            user_email=user_email,
            google_place_id=google_place_id,
        )
        yield result.summary
        return

    logfire.info("Generating new place details", user_email=user_email, google_place_id=google_place_id)
    async for chunk in GenAiAgentGuide(service_dal).get_place_details(place, translation, language):
        yield chunk


@gen_ai_router.post("/place-details")
async def get_place_details(
    request: PlaceDetailsAiRequest,
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
) -> StreamingResponse:
    logfire.info("Getting place details", user_email=current_user.email, google_place_id=request.google_place_id)

    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    if user is None:
        raise UserNotFoundError(current_user.user_id)

    place, translation = await _acquire_place_with_translation(
        request.google_place_id,
        user.preferred_language,
        service_dal,
    )

    async def stream_messages():
        async for chunk in _generate_place_details(
            place, translation, user.preferred_language, current_user.email, request.google_place_id, service_dal
        ):
            yield chunk.encode("utf-8")
        await service_dal.places_history_dal.add_new_place(current_user.user_id, place.id)

    return StreamingResponse(
        stream_messages(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )
