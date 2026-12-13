from typing import Any

import logfire
from geopy.distance import geodesic  # type: ignore[import-untyped]
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.logic.places.base_provider import BasePlacesProvider
from service.logic.places.places_client import PlacesClient
from service.models.exceptions import GeocodingError, PlacesSearchError
from service.models.location import (
    Address,
    Coordinates,
    GeocodingResult,
    NearbySearchResult,
    PlaceDetails,
    PlaceProvider,
    RadiusType,
)
from service.utils import language_alpha2_to_google_code


class GoogleMapsService(BasePlacesProvider):
    def __init__(self) -> None:
        self.cfg = get_config().google_maps
        self.api_key = self.cfg.maps_api_key
        self.places_client = PlacesClient(api_key=self.api_key)

        logfire.info(
            "GoogleMapsService initialized",
            radius_meters=self.cfg.radius_in_meters,
            max_results=self.cfg.max_results_per_location,
        )

    @property
    def provider_name(self) -> str:
        return PlaceProvider.GOOGLE.value

    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language: LanguageAlpha2,
    ) -> list[PlaceDetails]:
        """
        Search for nearby places using Google Places API.

        """
        google_language = language_alpha2_to_google_code(language)
        all_places = await self._search_all_place_types(coordinates, radius, google_language)
        filtered_places = self._filter_excluded_types(all_places)
        unique_places = self._deduplicate_places(filtered_places)
        unique_places.sort(key=lambda p: p.distance_meters)
        return unique_places[: self.cfg.max_results_per_location]

    async def reverse_geocode(self, coordinates: Coordinates, language_code: str | None = None) -> GeocodingResult:
        with logfire.span(
            "reverse_geocode",
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            language=language_code,
        ):
            try:
                logfire.debug(
                    "Calling Google Geocoding API",
                    lat=coordinates.latitude,
                    lng=coordinates.longitude,
                    language=language_code,
                )

                result = await self.places_client.reverse_geocode(coordinates, language_code)

                results = result.get("results", [])
                if not results:
                    logfire.error("No geocoding results found")
                    raise GeocodingError("Could not geocode coordinates")

                first_result = results[0]
                address = self._parse_address(first_result)

                geocoding_result = GeocodingResult(
                    coordinates=coordinates,
                    address=address,
                    place_id=first_result.get("place_id"),
                )

                logfire.info(
                    "Geocoding successful",
                    address=address.formatted_address,
                    place_id=geocoding_result.place_id,
                )

                return geocoding_result

            except GeocodingError:
                raise
            except Exception as e:
                logfire.exception("Unexpected error during geocoding", error=str(e))
                raise GeocodingError(f"Geocoding failed: {e}") from e

    async def find_nearby_places(
        self,
        coordinates: Coordinates,
        radius: RadiusType = get_config().google_maps.radius_in_meters,
        language_code: str = str(get_config().google_maps.default_language),
    ) -> NearbySearchResult:
        try:
            geocoding = await self.reverse_geocode(coordinates, language_code)

            logfire.debug(
                "Searching for nearby places",
                address=geocoding.address.formatted_address,
                types=self.cfg.default_place_types,
                language=language_code,
            )

            all_places = await self._search_all_place_types(coordinates, radius, language_code)

            filtered_places = self._filter_excluded_types(all_places)

            unique_places = self._deduplicate_places(filtered_places)

            unique_places.sort(key=lambda p: p.distance_meters)

            limited_places = unique_places[: self.cfg.max_results_per_location]

            result = NearbySearchResult(
                query_location=coordinates,
                query_address=geocoding.address.formatted_address,
                radius_meters=radius,
                places=limited_places,
                total_found=len(limited_places),
                language=LanguageAlpha2(language_code),
            )

            logfire.info(
                "Nearby search completed",
                total_found=result.total_found,
                address=result.query_address,
            )

            return result

        except GeocodingError:
            raise
        except Exception as e:
            logfire.exception("Error finding nearby places", error=str(e))
            raise PlacesSearchError(f"Failed to find nearby places: {e}") from e

    async def _search_all_place_types(
        self, coordinates: Coordinates, radius: RadiusType, language_code: str | None = None
    ) -> list[PlaceDetails]:
        all_places: list[PlaceDetails] = []

        result = await self.places_client.search_nearby(
            coordinates=coordinates,
            radius=radius,
            included_types=self.cfg.default_place_types,
            excluded_types=set(self.cfg.excluded_place_types),
            max_results=self.cfg.max_results_per_location,
            language_code=language_code,
        )

        places_data = result.get("places", [])

        for place in places_data:
            if self._should_filtered(place):
                continue
            place_details = self._parse_place_new(place, coordinates)
            all_places.append(place_details)

        return all_places

    def _should_filtered(self, place: dict[str, Any]) -> bool:
        user_rating_count = place.get("userRatingCount")
        rating = place.get("rating")

        return (
            not user_rating_count
            or not rating
            or user_rating_count < self.cfg.min_user_ratings_total
            or rating < self.cfg.min_rating
        )

    def _filter_excluded_types(self, places: list[PlaceDetails]) -> list[PlaceDetails]:
        excluded_types = set(self.cfg.excluded_place_types)
        filtered = [place for place in places if not any(place_type in excluded_types for place_type in place.types)]
        logfire.info(
            f"Filtered {len(filtered)} places by excluded types from {len(places)}",
            filtered_count=len(filtered),
            original_count=len(places),
        )
        return filtered

    @staticmethod
    def _parse_address(geocode_result: dict[str, Any]) -> Address:
        components = {comp["types"][0]: comp["long_name"] for comp in geocode_result.get("address_components", [])}

        return Address(
            formatted_address=geocode_result["formatted_address"],
            street_number=components.get("street_number"),
            street_name=components.get("route"),
            city=components.get("locality") or components.get("administrative_area_level_2"),
            state=components.get("administrative_area_level_1"),
            country=components.get("country"),
            postal_code=components.get("postal_code"),
        )

    def _parse_place_new(self, place: dict[str, Any], query_coords: Coordinates) -> PlaceDetails:
        location = place.get("location", {})
        place_coords = Coordinates(
            latitude=location.get("latitude", 0.0),
            longitude=location.get("longitude", 0.0),
        )

        distance = geodesic(
            (query_coords.latitude, query_coords.longitude),
            (place_coords.latitude, place_coords.longitude),
        ).meters

        display_name = place.get("displayName", {})
        name = display_name.get("text", "Unknown") if isinstance(display_name, dict) else "Unknown"

        types = place.get("types", [])
        category = types[0] if types else "unknown"

        place_id = place.get("id", "")

        thumbnail_url = None
        photos = place.get("photos", [])
        if photos:
            photo_name = photos[0].get("name")
            if photo_name:
                thumbnail_url = self.places_client.get_photo_url(photo_name, max_width=400)

        return PlaceDetails(
            place_id=place_id,
            provider=PlaceProvider.GOOGLE,
            name=name,
            category=category,
            coordinates=place_coords,
            address=place.get("formattedAddress", ""),
            rating=place.get("rating"),
            user_ratings_total=place.get("userRatingCount"),
            distance_meters=round(distance, 2),
            vicinity=place.get("formattedAddress"),
            types=types,
            thumbnail_url=thumbnail_url,
        )

    @staticmethod
    def _deduplicate_places(places: list[PlaceDetails]) -> list[PlaceDetails]:
        seen_ids = set()
        unique = []

        for place in places:
            if place.place_id not in seen_ids:
                seen_ids.add(place.place_id)
                unique.append(place)
            else:
                logfire.debug("Removed duplicate place", place_id=place.place_id, name=place.name)

        return unique


if __name__ == "__main__":
    import asyncio

    # 32.500367, 34.891432
    coords = Coordinates(latitude=32.500367, longitude=34.891432)
    result = asyncio.run(GoogleMapsService().find_nearby_places(coords, language_code="he", radius=300))
    print(result)
