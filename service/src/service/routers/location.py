from fastapi import APIRouter, Depends, Query
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.db.service_dal import service_dal_depends
from service.logic.places import PlacesService, get_places_service
from service.logic.places.google_maps_service import GoogleMapsService
from service.middleware.auth_middleware import get_current_user
from service.models import Coordinates, GeocodingResult, NearbySearchResult
from service.models.auth import JWTPayload
from service.models.location import LatitudeType, LongitudeType, RadiusType
from service.utils import language_alpha2_to_google_code

location_router = APIRouter(prefix="/location", tags=["location"])


async def get_user_language(
    service_dal: service_dal_depends,
    current_user: JWTPayload = Depends(get_current_user),
) -> LanguageAlpha2:
    if current_user.preferred_language is not None:
        return current_user.preferred_language
    user = await service_dal.users_dal.get_user_by_id(current_user.user_id)
    if user and user.preferred_language:
        return user.preferred_language
    return get_config().google_maps.default_language


@location_router.get("/street", response_model=GeocodingResult)
async def get_street_address(
    service_dal: service_dal_depends,
    latitude: LatitudeType = Query(description="Latitude coordinate"),
    longitude: LongitudeType = Query(description="Longitude coordinate"),
    current_user: JWTPayload = Depends(get_current_user),
) -> GeocodingResult:
    # Get user's preferred language
    user_language = await get_user_language(service_dal, current_user)
    google_language = language_alpha2_to_google_code(user_language)

    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()

    geocoding_result = await google_maps_service.reverse_geocode(coordinates, google_language)
    return geocoding_result


@location_router.get("/nearby", response_model=NearbySearchResult)
async def get_nearby_places(
    service_dal: service_dal_depends,
    latitude: LatitudeType = Query(description="Latitude coordinate"),
    longitude: LongitudeType = Query(description="Longitude coordinate"),
    radius: RadiusType = Query(description="Radius in meters", default=get_config().google_maps.radius_in_meters),
    current_user: JWTPayload = Depends(get_current_user),
    places_service: PlacesService = Depends(get_places_service),
) -> NearbySearchResult:
    # Get user's preferred language
    user_language = await get_user_language(service_dal, current_user)

    coordinates = Coordinates(latitude=latitude, longitude=longitude)

    # Search for nearby places from all providers (Google + OSM)
    nearby_search_result = await places_service.find_nearby_places(coordinates, user_language, radius)

    # Cache places with their translations and get internal IDs
    saved_places = await service_dal.places_dal.add_new_places_bulk(
        nearby_search_result.places,
        user_language,  # Store with ISO 639-1 code
    )

    # Build a map of (provider_id, provider) -> internal_id
    id_map = {(place_db.provider_id, place_db.provider): place_db.id for place_db, _ in saved_places}

    # Also get existing places that weren't returned by add_new_places_bulk
    # (because they already had translations)
    provider_ids = [p.place_id for p in nearby_search_result.places]
    existing_places = await service_dal.places_dal.get_places_by_provider_ids(provider_ids)
    for place_db in existing_places:
        if (place_db.provider_id, place_db.provider) not in id_map:
            id_map[(place_db.provider_id, place_db.provider)] = place_db.id

    # Update places in response with internal IDs
    for place in nearby_search_result.places:
        place.id = id_map.get((place.place_id, place.provider))

    # Add language info to response
    nearby_search_result.language = user_language

    return nearby_search_result
