import asyncio
from difflib import SequenceMatcher

import logfire
from geopy.distance import geodesic  # type: ignore[import-untyped]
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
                # Geocoding failure must not block nearby results.
                try:
                    geocoding = await self.google_service.reverse_geocode(coordinates, language)
                    query_address = geocoding.address.formatted_address
                except GeocodingError:
                    logfire.exception("Reverse geocoding failed; continuing without street label")
                    query_address = f"{coordinates.latitude:.5f}, {coordinates.longitude:.5f}"

                # Fetch from both providers in parallel
                google_places, overpass_places = await asyncio.gather(
                    self._fetch_google_places(coordinates, radius, language),
                    self._fetch_overpass_places(coordinates, radius, language),
                    return_exceptions=True,
                )

                google_failed = isinstance(google_places, Exception)
                overpass_failed = isinstance(overpass_places, Exception)

                # Handle potential exceptions from parallel calls
                if google_failed:
                    logfire.exception("Google places fetch failed")
                    google_places = []
                elif isinstance(google_places, BaseException):
                    raise google_places

                if overpass_failed:
                    logfire.exception("Overpass places fetch failed")
                    overpass_places = []
                elif isinstance(overpass_places, BaseException):
                    raise overpass_places

                if google_failed and overpass_failed:
                    raise PlacesSearchError("All place providers are unavailable")

                google_count = len(google_places)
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
                    query_address=query_address,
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

            except PlacesSearchError:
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

            # Proximity alone is not enough — also require compatible names/aliases.
            duplicate_key = self._find_duplicate_key(place, merged)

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
        place: PlaceDetails,
        merged: dict[tuple[float, float], PlaceDetails],
    ) -> tuple[float, float] | None:
        """Find a nearby place with a compatible name; proximity alone does not merge."""
        coords = (place.coordinates.latitude, place.coordinates.longitude)
        for existing_coords, existing in merged.items():
            distance = geodesic(coords, existing_coords).meters
            if distance > self.duplicate_threshold:
                continue
            if self._names_compatible(place.name, existing.name):
                return existing_coords
        return None

    @staticmethod
    def _normalize_place_name(name: str) -> str:
        cleaned = " ".join(name.casefold().replace("'", "").split())
        for token in (
            "cathedral",
            "church",
            "basilica",
            "palace",
            "museum",
            "park",
            "square",
            "the",
            "st.",
            "st",
            "saint",
            "of",
            "and",
        ):
            cleaned = cleaned.replace(f" {token} ", " ")
            if cleaned.startswith(token + " "):
                cleaned = cleaned[len(token) + 1 :]
            if cleaned.endswith(" " + token):
                cleaned = cleaned[: -(len(token) + 1)]
        return " ".join(cleaned.split())

    @classmethod
    def _names_compatible(cls, left: str, right: str) -> bool:
        a = " ".join(left.casefold().split())
        b = " ".join(right.casefold().split())
        if not a or not b:
            return False
        if a == b or a in b or b in a:
            return True
        na = cls._normalize_place_name(left)
        nb = cls._normalize_place_name(right)
        if not na or not nb:
            return False
        if na == nb or na in nb or nb in na:
            return True
        generic = {"place", "plaza", "centre", "center", "haus", "house", "cafe", "restaurant"}
        ta = {t for t in na.replace("-", " ").split() if len(t) > 3 and t not in generic}
        tb = {t for t in nb.replace("-", " ").split() if len(t) > 3 and t not in generic}
        shared = bool(ta and tb and (ta & tb))
        stem_match = any(
            len(shorter) >= 5 and longer.startswith(shorter[:5])
            for left_token in ta
            for right_token in tb
            for shorter, longer in [sorted((left_token, right_token), key=len)]
        )
        fuzzy = SequenceMatcher(None, na, nb).ratio() >= 0.62
        return shared or stem_match or fuzzy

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
