from functools import lru_cache

from service.logic.places.base_provider import BasePlacesProvider
from service.logic.places.google_maps_service import GoogleMapsService
from service.logic.places.overpass_service import OverpassService
from service.logic.places.places_service import PlacesService
from service.models.location import PlaceProvider


@lru_cache(maxsize=1)
def get_places_service() -> PlacesService:
    """Get singleton PlacesService instance for dependency injection."""
    return PlacesService()


__all__ = [
    "BasePlacesProvider",
    "GoogleMapsService",
    "OverpassService",
    "PlaceProvider",
    "PlacesService",
    "get_places_service",
]
