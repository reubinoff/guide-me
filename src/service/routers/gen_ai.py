import logfire
from fastapi import APIRouter, Depends

from service.config import get_config
from service.db.service_dal import service_dal_depends
from service.logic.genai.genai_agent_guide import GenAiAgentGuide
from service.logic.genai.models import PlaceDetailsAiRequest, PlaceDetailsAiResponse
from service.logic.places.places_client import PlacesClient
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.exceptions import PlaceNotFoundError, UserNotFoundError
from service.models.location import Coordinates, PlaceDetails
from service.utils import language_alpha2_to_google_code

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
        # Check if place exists without the required translation
        place = await service_dal.places_dal.get_place_by_google_place_id(request.google_place_id)
        if place is None:
            raise PlaceNotFoundError(request.google_place_id)

        # Place exists but translation for user's language doesn't exist
        # Fetch place details from Google API in user's language
        logfire.info(
            "Place exists but translation missing, fetching from Google API",
            google_place_id=request.google_place_id,
            language=str(user.preferred_language),
        )
        places_client = PlacesClient(api_key=get_config().google_maps.maps_api_key)
        google_language = language_alpha2_to_google_code(user.preferred_language)

        google_place_data = await places_client.get_place_details(
            place_id=f"places/{request.google_place_id}",
            fields=["id", "displayName", "formattedAddress"],
            language_code=google_language,
        )

        display_name = google_place_data.get("displayName", {})
        name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else "Unknown"
        address = google_place_data.get("formattedAddress", "")

        # Create PlaceDetails to use the existing add_new_place method
        place_details = PlaceDetails(
            place_id=request.google_place_id,
            name=name,
            category="",
            coordinates=Coordinates(latitude=place.latitude, longitude=place.longitude),
            address=address,
            distance_meters=0,
            thumbnail_url=place.thumbnail_url,
        )

        # This will add the translation since place already exists
        place, translation = await service_dal.places_dal.add_new_place(place_details, user.preferred_language)
    else:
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
    await service_dal.places_history_dal.add_new_place(current_user.user_id, place.id)
    return res
