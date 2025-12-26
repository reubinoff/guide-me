from collections.abc import AsyncGenerator
from io import BytesIO

import logfire
from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import ServiceDAL, service_dal_depends
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places import PlacesTable
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.places.places_client import PlacesClient
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import GenAiSpeechNotFoundError, PlaceNotFoundError
from service.models.location import Coordinates, PlaceDetails, PlaceProvider

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
    dependencies=[Depends(get_current_user)],
)


async def _acquire_place_with_translation(
    provider_id: str,
    language: LanguageAlpha2,
    service_dal: ServiceDAL,
    provider: PlaceProvider = PlaceProvider.GOOGLE,
) -> tuple[PlacesTable, PlaceTranslationsTable]:
    place_with_translation = await service_dal.places_dal.get_place_with_translation(
        provider_id,
        language,
        provider,
    )

    if place_with_translation is not None:
        return place_with_translation

    place = await service_dal.places_dal.get_place_by_provider_id(provider_id, provider)
    if place is None:
        raise PlaceNotFoundError(provider_id)

    # For Google places, fetch translation from Google API
    if provider == PlaceProvider.GOOGLE:
        logfire.info(
            "Place exists but translation missing, fetching from Google API",
            provider_id=provider_id,
            language=str(language),
        )
        places_client = PlacesClient(api_key=get_config().google_maps.maps_api_key)

        google_place_data = await places_client.get_place_details(
            place_id=f"places/{provider_id}",
            fields=["id", "displayName", "formattedAddress"],
            language_code=language,
        )

        display_name = google_place_data.get("displayName", {})
        name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else "Unknown"
        address = google_place_data.get("formattedAddress", "")
    else:
        # For OSM places, we can't fetch translations dynamically
        # Use existing data or empty values
        logfire.info(
            "OSM place exists but translation missing",
            provider_id=provider_id,
            language=str(language),
        )
        name = "Unknown"
        address = ""

    place_details = PlaceDetails(
        place_id=provider_id,
        provider=provider,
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
    provider_id: str,
    service_dal: ServiceDAL,
) -> AsyncGenerator[str]:
    result = await service_dal.gen_ai_dal.get_result_by_place_id(place.id, language)
    if result is not None:
        logfire.info(
            "Returning cached place details",
            user_email=user_email,
            provider_id=provider_id,
        )
        yield result.summary
        return

    logfire.info("Generating new place details", user_email=user_email, provider_id=provider_id)
    async for chunk in GenAiAgentGuide(service_dal).get_place_details(place, translation, language):
        yield chunk


@gen_ai_router.post(
    "/place/{provider_id}/details",
    description="Streams AI-generated details for a specific place as markdown chunks.",
    responses={200: {"content": {"text/plain": {}}}},
)
async def get_place_details(
    service_dal: service_dal_depends,
    provider_id: str = Path(..., description="The provider-specific place ID."),
    current_user: JWTPayload = Depends(get_current_user),
    provider: PlaceProvider = Query(default=PlaceProvider.GOOGLE, description="Place provider (google or osm)"),
) -> StreamingResponse:
    logfire.info("Getting place details", user_email=current_user.email, provider_id=provider_id, provider=provider)

    user = await service_dal.users_dal.get_or_raise_user_by_id(current_user.user_id)

    place, translation = await _acquire_place_with_translation(
        provider_id,
        user.preferred_language,
        service_dal,
        provider,
    )

    async def stream_messages():
        async for chunk in _generate_place_details(
            place, translation, user.preferred_language, current_user.email, provider_id, service_dal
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


@gen_ai_router.post(
    "/place/{provider_id}/speech",
    description="Generates AI-generated speech for a specific place.",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def generate_place_speech(
    service_dal: service_dal_depends,
    background_tasks: BackgroundTasks,
    provider_id: str = Path(..., description="The provider-specific place ID."),
    current_user: JWTPayload = Depends(get_current_user),
    provider: PlaceProvider = Query(default=PlaceProvider.GOOGLE, description="Place provider (google or osm)"),
) -> Response:
    logfire.info("generating place speech", user_email=current_user.email, provider_id=provider_id, provider=provider)

    user = await service_dal.users_dal.get_or_raise_user_by_id(current_user.user_id)

    place, translation = await _acquire_place_with_translation(
        provider_id,
        user.preferred_language,
        service_dal,
        provider,
    )
    result = await service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(place.id, user.preferred_language)
    if result is not None and result.guide_speech is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    async def generate_speech():
        guide = GenAiAgentGuide(service_dal)
        _ = await guide.get_guide_speech(place, translation, user.preferred_language)

    logfire.info("Adding background task to generate speech", user_email=current_user.email, provider_id=provider_id)
    background_tasks.add_task(generate_speech)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@gen_ai_router.get(
    "/place/{provider_id}/speech/ready",
    description="Checks if AI-generated speech for a specific place is ready.",
    response_class=StreamingResponse,
)
async def is_place_speech_ready(
    service_dal: service_dal_depends,
    provider_id: str = Path(..., description="The provider-specific place ID."),
    current_user: JWTPayload = Depends(get_current_user),
    provider: PlaceProvider = Query(default=PlaceProvider.GOOGLE, description="Place provider (google or osm)"),
) -> Response:
    logfire.info("Checking if place speech is ready", user_email=current_user.email, provider_id=provider_id)
    user = await service_dal.users_dal.get_or_raise_user_by_id(current_user.user_id)
    place, _ = await _acquire_place_with_translation(
        provider_id,
        user.preferred_language,
        service_dal,
        provider,
    )
    result = await service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(place.id, user.preferred_language)
    if result is not None and result.guide_speech is not None:
        return Response(status_code=status.HTTP_200_OK)
    return Response(status_code=status.HTTP_404_NOT_FOUND)


@gen_ai_router.get(
    "/place/{provider_id}/speech",
    description="Gets AI-generated speech for a specific place (Audio16Khz32KBitRateMonoMp3 format).",
    response_class=StreamingResponse,
)
async def get_place_speech_file(
    service_dal: service_dal_depends,
    provider_id: str = Path(..., description="The provider-specific place ID."),
    current_user: JWTPayload = Depends(get_current_user),
    provider: PlaceProvider = Query(default=PlaceProvider.GOOGLE, description="Place provider (google or osm)"),
) -> StreamingResponse:
    logfire.info("Getting place speech file", user_email=current_user.email, provider_id=provider_id)

    user = await service_dal.users_dal.get_or_raise_user_by_id(current_user.user_id)
    place, _ = await _acquire_place_with_translation(
        provider_id,
        user.preferred_language,
        service_dal,
        provider,
    )

    result = await service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(place.id, user.preferred_language)
    if result is None or result.guide_speech is None:
        raise GenAiSpeechNotFoundError(provider_id)
    return StreamingResponse(BytesIO(result.guide_speech), media_type="audio/mpeg")
