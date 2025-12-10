from fastapi import APIRouter, Depends, Query
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import service_dal_depends
from service.logic.places.service import GoogleMapsService
from service.middleware.auth_middleware import get_current_user
from service.models import Coordinates, GeocodingResult, NearbySearchResult
from service.models.auth import JWTPayload
from service.models.location import LatitudeType, LongitudeType, RadiusType
from service.utils import language_alpha2_to_google_code

location_router = APIRouter(prefix="/location", tags=["location"])


@location_router.get("/street", response_model=GeocodingResult)
async def get_street_address(
    latitude: LatitudeType = Query(description="Latitude coordinate", default=-37.857993),
    longitude: LongitudeType = Query(description="Longitude coordinate", default=144.865898),
    language: str | None = Query(
        description="Language code for results (e.g., 'en', 'es', 'fr', 'he', 'ar')", default=None
    ),
    current_user: JWTPayload = Depends(get_current_user),
) -> GeocodingResult:
    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()

    # Convert ISO 639-1 language code to Google's format if provided
    google_language = language_alpha2_to_google_code(LanguageAlpha2(language)) if language else None

    geocoding_result = await google_maps_service.reverse_geocode(coordinates, google_language)
    return geocoding_result


@location_router.get("/nearby", response_model=NearbySearchResult)
async def get_nearby_places(
    service_dal: service_dal_depends,
    latitude: LatitudeType = Query(description="Latitude coordinate", default=-37.857993),
    longitude: LongitudeType = Query(description="Longitude coordinate", default=144.865898),
    radius: RadiusType = Query(description="Radius in meters", default=get_config().google_maps.radius_in_meters),
    language: str | None = Query(
        description="Language code for results (e.g., 'en', 'es', 'fr', 'he', 'ar')", default=None
    ),
    current_user: JWTPayload = Depends(get_current_user),
) -> NearbySearchResult:
    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()

    # Convert ISO 639-1 language code to Google's format if provided
    google_language = language_alpha2_to_google_code(LanguageAlpha2(language)) if language else None

    nearby_search_result = await google_maps_service.find_nearby_places(coordinates, radius, google_language)
    await service_dal.places_dal.add_new_places_bulk(nearby_search_result.places)
    return nearby_search_result
