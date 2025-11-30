from fastapi import APIRouter, Query

from src.service.logic.places.google_maps_service import GoogleMapsService
from src.service.models import Coordinates, GeocodingResult, NearbySearchResult
from src.service.models.location import LatitudeType, LongitudeType

location_router = APIRouter(prefix="/location", tags=["location"])


@location_router.get("/street", response_model=GeocodingResult)
async def get_street_address(
    latitude: LatitudeType = Query(description="Latitude coordinate", default=32.185125),
    longitude: LongitudeType = Query(description="Longitude coordinate", default=34.853925),
) -> GeocodingResult:
    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()
    geocoding_result = await google_maps_service.reverse_geocode(coordinates)
    return geocoding_result


@location_router.get("/nearby", response_model=NearbySearchResult)
async def get_nearby_places(
    latitude: LatitudeType = Query(description="Latitude coordinate", default=32.185125),
    longitude: LongitudeType = Query(description="Longitude coordinate", default=34.853925),
) -> NearbySearchResult:
    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()
    nearby_search_result = await google_maps_service.find_nearby_places(coordinates)
    return nearby_search_result
