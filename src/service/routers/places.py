from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query

from service.db.service_dal import ServiceDAL, get_service_dal
from service.middleware.auth_middleware import get_current_user
from service.models.auth import JWTPayload
from service.models.places import PlaceResponse

DEFAULT_COUNT = 10
DEFAULT_SINCE_IN_DAYS = 7

places_router = APIRouter(prefix="/places", tags=["places"])


@places_router.get("", response_model=list[PlaceResponse])
async def get_places(
    current_user: JWTPayload = Depends(get_current_user),
    service_dal: ServiceDAL = Depends(get_service_dal),
    count: int = Query(default=DEFAULT_COUNT),
    since: datetime = Query(default=datetime.now() - timedelta(days=DEFAULT_SINCE_IN_DAYS)),
) -> list[PlaceResponse]:
    results = await service_dal.places_history_dal.get_places_by_user(current_user.email, since, count)
    return [PlaceResponse(place_id=result.places_history.place_id, place_name=result.place.name) for result in results]
