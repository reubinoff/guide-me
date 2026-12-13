from functools import lru_cache

from service.logic.places.base_provider import BasePlacesProvider
from service.logic.places.google_maps_service import GoogleMapsService
from service.logic.places.nominatim_service import NominatimService, get_nominatim_service
from service.logic.places.overpass_service import OverpassService
from service.logic.places.places_service import PlacesService
from service.logic.places.wikimedia_service import (
    # Backwards compatibility aliases
    ImageService,
    WikimediaService,
    get_image_service,
    get_wikimedia_service,
)
from service.models.location import PlaceProvider


@lru_cache(maxsize=1)
def get_places_service() -> PlacesService:
    """Get singleton PlacesService instance for dependency injection."""
    return PlacesService()


__all__ = [
    "BasePlacesProvider",
    "GoogleMapsService",
    "ImageService",  # Backwards compatibility alias
    "NominatimService",
    "OverpassService",
    "PlaceProvider",
    "PlacesService",
    "WikimediaService",
    "get_image_service",  # Backwards compatibility alias
    "get_nominatim_service",
    "get_places_service",
    "get_wikimedia_service",
]
