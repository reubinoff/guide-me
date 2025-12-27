from abc import ABC, abstractmethod

from pydantic_extra_types.language_code import LanguageAlpha2

from service.models.location import Coordinates, PlaceDetails, RadiusType


class BasePlacesProvider(ABC):
    """Abstract base class for places providers (Google, Overpass, etc.)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return the provider identifier (e.g., 'google', 'osm')."""
        ...

    @abstractmethod
    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language: LanguageAlpha2,
    ) -> list[PlaceDetails]:
        """
        Search for places near the given coordinates.
        """
        ...
