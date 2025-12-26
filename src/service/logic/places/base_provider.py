from abc import ABC, abstractmethod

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
        language_code: str | None = None,
    ) -> list[PlaceDetails]:
        """
        Search for places near the given coordinates.

        Args:
            coordinates: The center point for the search
            radius: Search radius in meters
            language_code: Optional language code for results

        Returns:
            List of PlaceDetails found by this provider
        """
        ...
