import asyncio

import logfire
from geopy.distance import geodesic
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.logic.places.google_maps_service import GoogleMapsService
from service.logic.places.overpass_service import OverpassService
from service.models.exceptions import GeocodingError, PlacesSearchError
from service.models.location import Coordinates, NearbySearchResult, PlaceDetails, RadiusType


class PlacesService:
    """
    Unified service that orchestrates multiple places providers.

    Fetches places from both Google Maps and Overpass (OSM) APIs,
    deduplicates results, and returns a merged NearbySearchResult.
    """

    def __init__(self) -> None:
        self.google_service = GoogleMapsService()
        self.overpass_service = OverpassService()
        self.cfg = get_config()
        self.duplicate_threshold = self.cfg.overpass.duplicate_distance_meters

        logfire.info(
            "PlacesService initialized",
            providers=["google", "osm"],
            duplicate_threshold_meters=self.duplicate_threshold,
        )

    async def find_nearby_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType | None = None,
        language_code: str | None = None,
    ) -> NearbySearchResult:
        """
        Find nearby places from all configured providers.

        Places are fetched in parallel from Google Maps and Overpass APIs,
        then merged and deduplicated. Google places take priority.

        Args:
            coordinates: The center point for the search
            radius: Search radius in meters (defaults to config value)
            language_code: Language code for results (defaults to config value)

        Returns:
            NearbySearchResult containing merged places from all providers
        """
        if radius is None:
            radius = self.cfg.google_maps.radius_in_meters
        if language_code is None:
            language_code = str(self.cfg.google_maps.default_language)

        with logfire.span(
            "places_service_find_nearby",
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            radius=radius,
            language=language_code,
        ):
            try:
                # Get geocoding result for the query address
                geocoding = await self.google_service.reverse_geocode(coordinates, language_code)

                # Fetch from both providers in parallel
                google_places, overpass_places = await asyncio.gather(
                    self._fetch_google_places(coordinates, radius, language_code),
                    self._fetch_overpass_places(coordinates, radius, language_code),
                    return_exceptions=True,
                )

                # Handle potential exceptions from parallel calls
                if isinstance(google_places, Exception):
                    logfire.exception("Google places fetch failed", error=str(google_places))
                    google_places = []
                if isinstance(overpass_places, Exception):
                    logfire.exception("Overpass places fetch failed", error=str(overpass_places))
                    overpass_places = []

                # Merge and deduplicate (Google has priority)
                merged_places = self._merge_and_deduplicate(google_places, overpass_places)

                # Sort by distance and limit
                merged_places.sort(key=lambda p: p.distance_meters)
                max_results = self.cfg.google_maps.max_results_per_location
                limited_places = merged_places[:max_results]

                # Calculate provider stats from the final limited results
                provider_stats = self._calculate_provider_stats(limited_places)

                result = NearbySearchResult(
                    query_location=coordinates,
                    query_address=geocoding.address.formatted_address,
                    radius_meters=radius,
                    places=limited_places,
                    total_found=len(limited_places),
                    language=LanguageAlpha2(language_code),
                    provider_stats=provider_stats,
                )

                logfire.info(
                    "PlacesService search completed",
                    total_found=result.total_found,
                    google_count=len(google_places) if isinstance(google_places, list) else 0,
                    overpass_count=len(overpass_places) if isinstance(overpass_places, list) else 0,
                    address=result.query_address,
                )

                return result

            except GeocodingError:
                raise
            except Exception as e:
                logfire.exception("Error in PlacesService.find_nearby_places", error=str(e))
                raise PlacesSearchError(f"Failed to find nearby places: {e}") from e

    async def _fetch_google_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language_code: str,
    ) -> list[PlaceDetails]:
        """Fetch places from Google Maps API."""
        return await self.google_service.search_nearby(coordinates, radius, language_code)

    async def _fetch_overpass_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language_code: str | None,
    ) -> list[PlaceDetails]:
        """Fetch places from Overpass API (if enabled)."""
        if not self.cfg.overpass.enabled:
            logfire.debug("Overpass API is disabled in PlacesService, skipping")
            return []
        return await self.overpass_service.search_nearby(coordinates, radius, language_code)

    @staticmethod
    def _calculate_provider_stats(places: list[PlaceDetails]) -> dict[str, int]:
        """Calculate the count of places from each provider."""
        stats: dict[str, int] = {}
        for place in places:
            provider = place.provider
            stats[provider] = stats.get(provider, 0) + 1
        return stats

    def _merge_and_deduplicate(
        self,
        google_places: list[PlaceDetails],
        overpass_places: list[PlaceDetails],
    ) -> list[PlaceDetails]:
        """
        Merge places from both providers, removing duplicates.

        Google places are added first (they have priority).
        Overpass places that are within the duplicate threshold distance
        of any Google place are considered duplicates and skipped.
        """
        # Add all Google places first (they have priority)
        merged: list[PlaceDetails] = list(google_places)

        # Add Overpass places that are not duplicates
        google_coords = [(p.coordinates.latitude, p.coordinates.longitude) for p in google_places]

        duplicates_skipped = 0
        for osm_place in overpass_places:
            if self._is_duplicate(osm_place, google_coords):
                duplicates_skipped += 1
                logfire.debug(
                    "Skipping duplicate Overpass place",
                    name=osm_place.name,
                    place_id=osm_place.place_id,
                )
                continue
            merged.append(osm_place)

        logfire.info(
            "Merged places from providers",
            google_count=len(google_places),
            overpass_count=len(overpass_places),
            duplicates_skipped=duplicates_skipped,
            total_merged=len(merged),
        )

        return merged

    def _is_duplicate(
        self,
        place: PlaceDetails,
        existing_coords: list[tuple[float, float]],
    ) -> bool:
        """
        Check if a place is a duplicate based on proximity to existing places.

        A place is considered a duplicate if it's within the configured
        threshold distance of any existing place.
        """
        place_coords = (place.coordinates.latitude, place.coordinates.longitude)

        for existing in existing_coords:
            distance = geodesic(place_coords, existing).meters
            if distance <= self.duplicate_threshold:
                return True

        return False


# Keep backward compatibility - this can be used as a drop-in replacement
if __name__ == "__main__":
    import asyncio

    coords = Coordinates(latitude=32.500367, longitude=34.891432)
    result = asyncio.run(PlacesService().find_nearby_places(coords, language_code="he", radius=300))
    print(result)
