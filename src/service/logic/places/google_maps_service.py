# flake8: noqa: E501
import logfire
from geopy.distance import geodesic

from src.service.config import get_config
from src.service.logic.places.places_client import PlacesClient
from src.service.models.exceptions import GeocodingError, PlacesSearchError
from src.service.models.location import (
    Address,
    Coordinates,
    GeocodingResult,
    NearbySearchResult,
    PlaceDetails,
)


class GoogleMapsService:
    def __init__(self):
        config = get_config()
        self.api_key = config.google_maps_api_key
        self.places_client = PlacesClient(api_key=self.api_key)
        self.config = config

        logfire.info(
            "GoogleMapsService initialized",
            radius_meters=config.radius_in_meters,
            max_results=config.max_results_per_location,
        )

    async def reverse_geocode(self, coordinates: Coordinates) -> GeocodingResult:
        with logfire.span("reverse_geocode", latitude=coordinates.latitude, longitude=coordinates.longitude):
            try:
                logfire.debug("Calling Google Geocoding API", lat=coordinates.latitude, lng=coordinates.longitude)

                result = await self.places_client.reverse_geocode(coordinates)

                results = result.get("results", [])
                if not results:
                    logfire.error("No geocoding results found")
                    raise GeocodingError("Could not geocode coordinates")

                first_result = results[0]
                address = self._parse_address(first_result)

                geocoding_result = GeocodingResult(
                    coordinates=coordinates, address=address, place_id=first_result.get("place_id")
                )

                logfire.info(
                    "Geocoding successful", address=address.formatted_address, place_id=geocoding_result.place_id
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
    ) -> NearbySearchResult:
        radius = self.config.radius_in_meters
        types = self.config.default_place_types
        max_res = self.config.max_results_per_location

        try:
            geocoding = await self.reverse_geocode(coordinates)

            logfire.debug("Searching for nearby places", address=geocoding.address.formatted_address, types=types)

            all_places = await self._search_all_place_types(coordinates, radius, types)

            filtered_places = self._filter_excluded_types(all_places)

            unique_places = self._deduplicate_places(filtered_places)

            unique_places.sort(key=lambda p: p.distance_meters)

            limited_places = unique_places[:max_res]

            result = NearbySearchResult(
                query_location=coordinates,
                query_address=geocoding.address.formatted_address,
                radius_meters=radius,
                places=limited_places,
                total_found=len(limited_places),
            )

            logfire.info("Nearby search completed", total_found=result.total_found, address=result.query_address)

            return result

        except GeocodingError:
            raise
        except Exception as e:
            logfire.exception("Error finding nearby places", error=str(e))
            raise PlacesSearchError(f"Failed to find nearby places: {e}") from e

    async def _search_all_place_types(
        self, coordinates: Coordinates, radius: int, types: list[str]
    ) -> list[PlaceDetails]:
        all_places: list[PlaceDetails] = []

        result = await self.places_client.search_nearby(
            coordinates=coordinates,
            radius=radius,
            included_types=types,
            excluded_types=self.config.excluded_place_types,
            max_results=20,
        )

        places_data = result.get("places", [])

        for place in places_data:
            if self._should_filtered_new(place):
                continue
            place_details = self._parse_place_new(place, coordinates)
            all_places.append(place_details)

        return all_places

    def _should_filtered_new(self, place: dict) -> bool:
        user_rating_count = place.get("userRatingCount")
        rating = place.get("rating")

        return (
            not user_rating_count
            or not rating
            or user_rating_count < self.config.min_user_ratings_total
            or rating < self.config.min_rating
        )

    def _filter_excluded_types(self, places: list[PlaceDetails]) -> list[PlaceDetails]:
        excluded_types = set(self.config.excluded_place_types)
        filtered = [place for place in places if not any(place_type in excluded_types for place_type in place.types)]
        logfire.info(
            f"Filtered {len(filtered)} places by excluded types from {len(places)}",
            filtered_count=len(filtered),
            original_count=len(places),
        )
        return filtered

    @staticmethod
    def _parse_address(geocode_result: dict) -> Address:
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

    def _parse_place_new(self, place: dict, query_coords: Coordinates) -> PlaceDetails:
        location = place.get("location", {})
        place_coords = Coordinates(latitude=location.get("latitude", 0.0), longitude=location.get("longitude", 0.0))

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

    async def _find_thumbnail(self, place_id: str) -> str | None:
        try:
            logfire.debug("Fetching photo for place", place_id=place_id)

            place_details = await self.places_client.get_place_details(place_id, fields=["photos"])

            photos = place_details.get("photos", [])

            if not photos:
                logfire.debug("No photos found for place", place_id=place_id)
                return None

            photo_name = photos[0].get("name")

            if not photo_name:
                logfire.debug("No photo name found", place_id=place_id)
                return None

            thumbnail_url = self.places_client.get_photo_url(photo_name, max_width=400)

            logfire.info("Thumbnail found for place", place_id=place_id, url=thumbnail_url)

            return thumbnail_url

        except Exception as e:
            logfire.exception("Error fetching thumbnail for place", place_id=place_id, error=str(e))
            return None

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
