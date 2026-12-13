from collections.abc import AsyncGenerator
from io import BytesIO

import logfire
from fastapi import APIRouter, BackgroundTasks, Depends, Header, Path, Response, status
from fastapi.responses import StreamingResponse
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import ENGLISH_LANGUAGE, get_config
from service.db.service_dal import ServiceDAL, service_dal_depends
from service.db.tables.place_translations import PlaceTranslationsTable
from service.db.tables.places import PlacesTable
from service.logic.auth.preferred_language import resolve_preferred_language
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.speech_jobs import speech_jobs
from service.logic.genai.stream_protocol import frame_text_stream, prefers_framed_stream
from service.logic.places.places_client import PlacesClient
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import GenAiSpeechNotFoundError, PlaceNotFoundError, PlaceTranslationNotFoundError
from service.models.location import PlaceProvider
from service.models.places import SpeechReadiness

DEFAULT_LANGUAGE = get_config().google_maps.default_language

gen_ai_router = APIRouter(
    prefix="/gen-ai",
    tags=["gen-ai"],
    dependencies=[Depends(get_current_user)],
)


async def _fetch_and_create_translation(
    place: PlacesTable,
    language: LanguageAlpha2,
    service_dal: ServiceDAL,
) -> PlaceTranslationsTable | None:
    """Fetch place details from Google in the requested language and persist a new translation."""
    if place.provider != PlaceProvider.GOOGLE:
        return None

    try:
        places_client = PlacesClient(api_key=get_config().google_maps.maps_api_key)
        result = await places_client.get_place_details(
            f"places/{place.provider_id}",
            fields=["displayName", "formattedAddress"],
            language_code=language,
        )

        display_name = result.get("displayName", {})
        name = display_name.get("text") if isinstance(display_name, dict) else None
        address = result.get("formattedAddress")

        if not name or not address:
            logfire.warn(
                "Google API returned incomplete data for translation",
                place_id=place.id,
                provider_id=place.provider_id,
                language=str(language),
            )
            return None

        translation = await service_dal.places_dal.add_translation_for_place(
            place.id,
            language,
            name,
            address,
        )
        logfire.info(
            "Created new translation from Google API",
            place_id=place.id,
            provider_id=place.provider_id,
            language=str(language),
            name=name,
        )
        return translation
    except Exception:
        logfire.exception(
            "Failed to fetch translation from Google API",
            place_id=place.id,
            provider_id=place.provider_id,
            language=str(language),
        )
        return None


async def _get_place_with_translation(
    place_id: int,
    language: LanguageAlpha2,
    service_dal: ServiceDAL,
) -> tuple[PlacesTable, PlaceTranslationsTable]:
    """
    Get place with translation by internal ID.

    Fallback chain:
    1. Try requested language (DAL also tries configured default)
    2. Try English as universal fallback
    3. Fetch translation from Google API and persist it
    4. Use any available translation as last resort
    """
    logfire.info("Getting place with translation", place_id=place_id, language=language)
    place_with_translation = await service_dal.places_dal.get_place_with_translation_by_id(
        place_id,
        language,
    )

    if place_with_translation is not None:
        return place_with_translation

    place = await service_dal.places_dal.get_place_by_id(place_id)
    if place is None:
        raise PlaceNotFoundError(str(place_id))

    if ENGLISH_LANGUAGE not in (language, DEFAULT_LANGUAGE):
        logfire.info(
            "Trying English fallback for translation",
            place_id=place_id,
            requested_language=str(language),
        )
        result = await service_dal.places_dal.get_place_with_translation_by_id(
            place_id,
            ENGLISH_LANGUAGE,
            fallback_language=ENGLISH_LANGUAGE,
        )
        if result is not None:
            logfire.info(
                "Using English fallback translation",
                place_id=place_id,
                requested_language=str(language),
            )
            return result

    translation = await _fetch_and_create_translation(place, language, service_dal)
    if translation is not None:
        return place, translation

    any_translation = await service_dal.places_dal.get_any_translation_for_place(place_id)
    if any_translation is not None:
        logfire.info(
            "Using fallback translation in different language",
            place_id=place_id,
            requested_language=str(language),
            actual_language=str(any_translation.language),
        )
        return place, any_translation

    logfire.warn(
        "Place exists but no translation could be found or generated",
        place_id=place_id,
        requested_language=str(language),
    )
    raise PlaceTranslationNotFoundError(str(place_id), str(language))


async def _generate_place_details(
    place: PlacesTable,
    translation: PlaceTranslationsTable,
    language: LanguageAlpha2,
    user_email: str,
    place_id: int,
    service_dal: ServiceDAL,
) -> AsyncGenerator[str]:
    result = await service_dal.gen_ai_dal.get_completed_summary_by_place_id(place.id, language)
    if result is not None:
        logfire.info(
            "Returning cached place details",
            user_email=user_email,
            place_id=place_id,
        )
        yield result.summary
        return

    logfire.info("Generating new place details", user_email=user_email, place_id=place_id)
    async for chunk in GenAiAgentGuide(service_dal).get_place_details(place, translation, language):
        yield chunk


@gen_ai_router.post(
    "/place/{place_id}/details",
    description="Streams AI-generated details for a specific place as markdown chunks.",
    responses={200: {"content": {"text/plain": {}}}},
)
async def get_place_details(
    service_dal: service_dal_depends,
    place_id: int = Path(..., description="The internal place ID from the database."),
    current_user: JWTPayload = Depends(get_current_user),
    accept: str | None = Header(default=None),
) -> StreamingResponse:
    logfire.info("Getting place details", user_email=current_user.email, place_id=place_id)
    framed = prefers_framed_stream(accept)
    language = await resolve_preferred_language(service_dal, current_user)

    place, translation = await _get_place_with_translation(
        place_id,
        language,
        service_dal,
    )

    async def stream_messages() -> AsyncGenerator[bytes]:
        text_stream = _generate_place_details(
            place,
            translation,
            language,
            current_user.email,
            place_id,
            service_dal,
        )
        if framed:
            async for payload in frame_text_stream(text_stream):
                yield payload
        else:
            async for chunk in text_stream:
                yield chunk.encode("utf-8")
        await service_dal.places_history_dal.add_new_place(current_user.user_id, place.id)

    return StreamingResponse(
        stream_messages(),
        media_type="application/x-ndjson" if framed else "text/plain",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
        },
    )


@gen_ai_router.post(
    "/place/{place_id}/speech",
    description="Generates AI-generated speech for a specific place.",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def generate_place_speech(
    service_dal: service_dal_depends,
    background_tasks: BackgroundTasks,
    place_id: int = Path(..., description="The internal place ID from the database."),
    current_user: JWTPayload = Depends(get_current_user),
) -> Response:
    logfire.info("generating place speech", user_email=current_user.email, place_id=place_id)

    language = await resolve_preferred_language(service_dal, current_user)
    place, translation = await _get_place_with_translation(
        place_id,
        language,
        service_dal,
    )
    result = await service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(
        place.id,
        language,
    )
    if result is not None and result.guide_speech is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    claimed = await speech_jobs.try_claim(place.id, language)
    if not claimed:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    async def generate_speech() -> None:
        try:
            guide = GenAiAgentGuide(service_dal)
            _ = await guide.get_guide_speech(
                place,
                translation,
                language,
            )
            await speech_jobs.release(place.id, language)
        except Exception:
            logfire.exception("Speech generation failed", place_id=place.id, language=str(language))
            await speech_jobs.mark_failed(place.id, language)
            raise

    logfire.info("Adding background task to generate speech", user_email=current_user.email, place_id=place_id)
    background_tasks.add_task(generate_speech)

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@gen_ai_router.get(
    "/place/{place_id}/speech/ready",
    description="Checks if AI-generated speech for a specific place is ready.",
    response_model=SpeechReadiness,
)
async def is_place_speech_ready(
    service_dal: service_dal_depends,
    place_id: int = Path(..., description="The internal place ID from the database."),
    current_user: JWTPayload = Depends(get_current_user),
) -> SpeechReadiness:
    logfire.info("Checking if place speech is ready", user_email=current_user.email, place_id=place_id)
    language = await resolve_preferred_language(service_dal, current_user)
    place, _ = await _get_place_with_translation(
        place_id,
        language,
        service_dal,
    )
    ready = await service_dal.gen_ai_dal.is_guide_speech_ready(place.id, language)
    return SpeechReadiness(ready=ready)


@gen_ai_router.get(
    "/place/{place_id}/speech",
    description="Gets AI-generated speech for a specific place (Audio16Khz32KBitRateMonoMp3 format).",
    response_class=StreamingResponse,
)
async def get_place_speech_file(
    service_dal: service_dal_depends,
    place_id: int = Path(..., description="The internal place ID from the database."),
    current_user: JWTPayload = Depends(get_current_user),
) -> StreamingResponse:
    logfire.info("Getting place speech file", user_email=current_user.email, place_id=place_id)

    language = await resolve_preferred_language(service_dal, current_user)
    place, _ = await _get_place_with_translation(
        place_id,
        language,
        service_dal,
    )

    result = await service_dal.gen_ai_dal.get_guide_speech_result_by_place_id(
        place.id,
        language,
    )
    if result is None or result.guide_speech is None:
        raise GenAiSpeechNotFoundError(str(place_id))
    return StreamingResponse(BytesIO(result.guide_speech), media_type="audio/mpeg")
