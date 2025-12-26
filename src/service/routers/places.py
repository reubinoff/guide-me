from datetime import UTC, datetime, timedelta

import logfire
from fastapi import APIRouter, Depends, HTTPException, Query

from service.config import get_config
from service.db.service_dal import service_dal_depends
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.location import PlaceProvider
from service.models.places import Coordinates, PlaceResponse, SinglePlaceResponse

DEFAULT_COUNT = 10
DEFAULT_SINCE_IN_DAYS = 7

places_router = APIRouter(prefix="/places", tags=["places"])


def get_default_since() -> datetime:
    return datetime.now(UTC) - timedelta(days=DEFAULT_SINCE_IN_DAYS)


@places_router.get("", response_model=list[PlaceResponse])
async def get_places_history(
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
    count: int = Query(default=DEFAULT_COUNT),
    since: datetime = Query(default_factory=get_default_since),
) -> list[PlaceResponse]:
    logfire.info("Getting places history for user", user_email=current_user.email, count=count, since=since)

    # Get user's preferred language
    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    user_language = user.preferred_language if user else get_config().google_maps.default_language

    results = await service_dal.places_history_dal.get_places_by_user(current_user.user_id, since, count, user_language)
    return [
        PlaceResponse(
            place_id=result.places_history.place_id,
            provider_id=result.place.provider_id,
            provider=result.place.provider,
            place_name=result.translation.name if result.translation else "",
            address=result.translation.address if result.translation else "",
            latitude=result.place.latitude,
            longitude=result.place.longitude,
            thumbnail_url=result.place.thumbnail_url,
        )
        for result in results
        if result.place is not None
    ]


@places_router.get("/{provider_id}", response_model=SinglePlaceResponse)
async def get_place_by_id(
    provider_id: str,
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
    provider: PlaceProvider = Query(default=PlaceProvider.GOOGLE, description="Place provider (google or osm)"),
) -> SinglePlaceResponse:
    """Get a single place by provider ID for deep linking."""
    logfire.info(
        "Getting place by provider_id",
        user_email=current_user.email,
        provider_id=provider_id,
        provider=provider,
    )

    # Get user's preferred language
    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    user_language = user.preferred_language if user else get_config().google_maps.default_language

    # Get place with translation
    result = await service_dal.places_dal.get_place_with_translation(provider_id, user_language, provider)

    if not result:
        raise HTTPException(status_code=404, detail=f"Place not found: {provider_id}")

    place, translation = result

    return SinglePlaceResponse(
        place_id=place.provider_id,
        provider=place.provider,
        name=translation.name,
        category="",  # Not stored in DB, can be populated if needed
        coordinates=Coordinates(latitude=place.latitude, longitude=place.longitude),
        address=translation.address,
        rating=0.0,  # Not stored for shared places
        user_ratings_total=0,  # Not stored for shared places
        distance_meters=0.0,  # Not relevant for shared places
        vicinity=translation.address,  # Use address as vicinity
        types=[],  # Not stored in DB
        thumbnail_url=place.thumbnail_url or "",
    )
