from datetime import UTC, datetime, timedelta

import logfire
from fastapi import APIRouter, Depends, Query

from service.config import get_config
from service.db.service_dal import service_dal_depends
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.places import PlaceResponse

DEFAULT_COUNT = 10
DEFAULT_SINCE_IN_DAYS = 7

places_router = APIRouter(prefix="/places", tags=["places"])


@places_router.get("", response_model=list[PlaceResponse])
async def get_places(
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
    count: int = Query(default=DEFAULT_COUNT),
    since: datetime | None = Query(default=None, description="Filter places since this date. Defaults to 7 days ago."),
) -> list[PlaceResponse]:
    # Compute default at runtime to avoid stale date bug
    if since is None:
        since = datetime.now(UTC) - timedelta(days=DEFAULT_SINCE_IN_DAYS)

    logfire.info("Getting places for user", user_email=current_user.email, count=count, since=since)

    # Get user's preferred language
    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    user_language = user.preferred_language if user else get_config().google_maps.default_language

    results = await service_dal.places_history_dal.get_places_by_user(current_user.email, since, count, user_language)
    return [
        PlaceResponse(
            place_id=result.places_history.place_id,
            google_place_id=result.place.google_place_id,
            place_name=result.translation.name if result.translation else "",
            address=result.translation.address if result.translation else "",
            latitude=result.place.latitude,
            longitude=result.place.longitude,
            thumbnail_url=result.place.thumbnail_url,
        )
        for result in results
        if result.place is not None
    ]
