import asyncio
from collections.abc import KeysView

import logfire
from geopy.distance import geodesic
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.logic.places.google_maps_service import GoogleMapsService
from service.logic.places.overpass_service import OverpassService
from service.models.exceptions import GeocodingError, PlacesSearchError
from service.models.location import Coordinates, NearbySearchResult, PlaceDetails, PlaceProvider, RadiusType

# Rating threshold below which Google places are considered low quality
LOW_QUALITY_RATING_THRESHOLD = 3.0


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
        language: LanguageAlpha2,
        radius: RadiusType | None = None,
    ) -> NearbySearchResult:
        """
        Find nearby places from all configured providers.

        """
        if radius is None:
            radius = self.cfg.google_maps.radius_in_meters

        with logfire.span(
            "places_service_find_nearby",
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            radius=radius,
            language=language,
        ):
            try:
                # Get geocoding result for the query address
                geocoding = await self.google_service.reverse_geocode(coordinates, language)

                # Fetch from both providers in parallel
                google_places, overpass_places = await asyncio.gather(
                    self._fetch_google_places(coordinates, radius, language),
                    self._fetch_overpass_places(coordinates, radius, language),
                    return_exceptions=True,
                )

                # Handle potential exceptions from parallel calls
                google_count = 0
                overpass_count = 0
                if isinstance(google_places, Exception):
                    logfire.exception("Google places fetch failed")
                    google_places = []
                else:
                    google_count = len(google_places)

                if isinstance(overpass_places, Exception):
                    logfire.exception("Overpass places fetch failed")
                    overpass_places = []
                else:
                    overpass_count = len(overpass_places)

                # Merge and deduplicate with quality-based comparison
                merged_places, merge_stats = self._merge_and_deduplicate(google_places, overpass_places)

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
                    language=language,
                    provider_stats=provider_stats,
                )

                # Enhanced provider statistics logging
                total_found = result.total_found
                google_final = provider_stats.get(PlaceProvider.GOOGLE, 0)
                osm_final = provider_stats.get(PlaceProvider.OSM, 0)

                logfire.info(
                    "PlacesService search completed",
                    total_found=total_found,
                    google_raw_count=google_count,
                    overpass_raw_count=overpass_count,
                    google_final_count=google_final,
                    osm_final_count=osm_final,
                    google_percentage=round(google_final / max(total_found, 1) * 100, 1),
                    osm_percentage=round(osm_final / max(total_found, 1) * 100, 1),
                    duplicates_removed=merge_stats["duplicates_skipped"],
                    quality_swaps=merge_stats["quality_swaps"],
                    address=result.query_address,
                    radius=radius,
                    language=str(language),
                )

                return result

            except GeocodingError:
                raise
            except Exception:
                logfire.exception("Error in PlacesService.find_nearby_places")
                raise PlacesSearchError("Failed to find nearby places") from None

    async def _fetch_google_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language: LanguageAlpha2,
    ) -> list[PlaceDetails]:
        """Fetch places from Google Maps API."""
        return await self.google_service.search_nearby(coordinates, radius, language)

    async def _fetch_overpass_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language: LanguageAlpha2,
    ) -> list[PlaceDetails]:
        """Fetch places from Overpass API (if enabled)."""
        if not self.cfg.overpass.enabled:
            logfire.debug("Overpass API is disabled in PlacesService, skipping")
            return []
        return await self.overpass_service.search_nearby(coordinates, radius, language)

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
    ) -> tuple[list[PlaceDetails], dict[str, int]]:
        """
        Merge places from both providers, preferring higher quality when duplicates found.

        Uses quality-based comparison to decide which duplicate to keep:
        - Google places with good ratings (>= 3.0) are preferred
        - Places with thumbnails are preferred over those without
        - OSM places can replace low-quality Google places

        Returns:
            Tuple of (merged places list, stats dict with duplicates_skipped and quality_swaps)
        """
        # Use dict with coords as key to track merged places
        merged: dict[tuple[float, float], PlaceDetails] = {}

        # Process all places from both providers
        all_places = list(google_places) + list(overpass_places)

        duplicates_skipped = 0
        quality_swaps = 0

        for place in all_places:
            coords = (place.coordinates.latitude, place.coordinates.longitude)

            # Find if this is a duplicate of any existing place
            duplicate_key = self._find_duplicate_key(coords, merged.keys())

            if duplicate_key is not None:
                existing = merged[duplicate_key]
                if self._is_better_quality(place, existing):
                    # Replace with better quality place
                    merged[duplicate_key] = place
                    quality_swaps += 1
                    logfire.debug(
                        "Replaced place with better quality",
                        old_name=existing.name,
                        old_provider=existing.provider,
                        new_name=place.name,
                        new_provider=place.provider,
                    )
                else:
                    duplicates_skipped += 1
                    logfire.debug(
                        "Skipping duplicate place (lower quality)",
                        name=place.name,
                        provider=place.provider,
                        place_id=place.place_id,
                    )
            else:
                merged[coords] = place

        logfire.info(
            "Merged places from providers",
            google_count=len(google_places),
            overpass_count=len(overpass_places),
            duplicates_skipped=duplicates_skipped,
            quality_swaps=quality_swaps,
            total_merged=len(merged),
        )

        stats = {
            "duplicates_skipped": duplicates_skipped,
            "quality_swaps": quality_swaps,
        }
        return list(merged.values()), stats

    def _find_duplicate_key(
        self,
        coords: tuple[float, float],
        existing_coords: KeysView[tuple[float, float]],
    ) -> tuple[float, float] | None:
        """Find an existing coordinate key that is within duplicate threshold distance."""
        for existing in existing_coords:
            distance = geodesic(coords, existing).meters
            if distance <= self.duplicate_threshold:
                return existing
        return None

    def _is_better_quality(self, candidate: PlaceDetails, existing: PlaceDetails) -> bool:
        """
        Determine if candidate place is better quality than existing place.

        Quality criteria:
        1. Google places with good ratings (>= 3.0) are high quality
        2. OSM places only win if Google has low ratings or no rating
        3. Places with thumbnails are preferred over those without
        """
        # If existing is Google with good rating (>= 3.0), it wins
        if (
            existing.provider == PlaceProvider.GOOGLE
            and existing.rating is not None
            and existing.rating >= LOW_QUALITY_RATING_THRESHOLD
        ):
            # Google place has good rating - only replace if candidate has even better rating
            if candidate.provider == PlaceProvider.GOOGLE and candidate.rating is not None:
                return candidate.rating > existing.rating
            return False

        # Existing Google place has low rating - OSM with thumbnail can win
        if (
            existing.provider == PlaceProvider.GOOGLE
            and candidate.provider == PlaceProvider.OSM
            and candidate.thumbnail_url
        ):
            return True

        # If candidate has thumbnail but existing doesn't, prefer candidate
        if candidate.thumbnail_url and not existing.thumbnail_url:
            return True

        # If existing has no rating and candidate is Google with rating, prefer candidate
        # Default: keep existing (first one wins if equal quality)
        return existing.rating is None and candidate.provider == PlaceProvider.GOOGLE and candidate.rating is not None


# Keep backward compatibility - this can be used as a drop-in replacement
if __name__ == "__main__":
    import asyncio

    coords = Coordinates(latitude=32.500367, longitude=34.891432)
    result = asyncio.run(PlacesService().find_nearby_places(coords, language=LanguageAlpha2("he"), radius=300))
    print(result)
