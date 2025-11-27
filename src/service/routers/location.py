from fastapi import APIRouter, Query

from service.logic.google_maps_service import GoogleMapsService
from service.models import Coordinates, GeocodingResult
from service.models.location import LatitudeType, LongitudeType

location_router = APIRouter(prefix="/location", tags=["location"])


@location_router.get("/street", response_model=GeocodingResult)
async def get_street_address(
    latitude: LatitudeType = Query(description="Latitude coordinate", default=32.185125),
    longitude: LongitudeType = Query(description="Longitude coordinate", default=34.853925),
) -> GeocodingResult:
    coordinates = Coordinates(latitude=latitude, longitude=longitude)
    google_maps_service = GoogleMapsService()
    geocoding_result = google_maps_service.reverse_geocode(coordinates)
    return geocoding_result
