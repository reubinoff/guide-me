# flake8: noqa: E501
import googlemaps
import logfire
from geopy.distance import geodesic

from src.service.config import get_config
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
        self.client = googlemaps.Client(key=self.api_key)
        self.config = config

        logfire.info(
            "GoogleMapsService initialized",
            radius_meters=config.radius_in_meters,
            max_results=config.max_results_per_location,
        )

    def reverse_geocode(self, coordinates: Coordinates) -> GeocodingResult:
        with logfire.span("reverse_geocode", latitude=coordinates.latitude, longitude=coordinates.longitude):
            try:
                logfire.debug("Calling Google Geocoding API", lat=coordinates.latitude, lng=coordinates.longitude)

                result = self.client.reverse_geocode((coordinates.latitude, coordinates.longitude))

                if not result:
                    logfire.error("No geocoding results found")
                    raise GeocodingError("Could not geocode coordinates")

                first_result = result[0]
                address = self._parse_address(first_result)

                geocoding_result = GeocodingResult(
                    coordinates=coordinates, address=address, place_id=first_result.get("place_id")
                )

                logfire.info(
                    "Geocoding successful", address=address.formatted_address, place_id=geocoding_result.place_id
                )

                return geocoding_result

            except googlemaps.exceptions.ApiError as e:
                logfire.exception("Google Maps API error during geocoding", error=str(e))
                raise GeocodingError(f"Geocoding failed: {e}") from e
            except GeocodingError:
                raise
            except Exception as e:
                logfire.exception("Unexpected error during geocoding", error=str(e))
                raise

    def find_nearby_places(
        self,
        coordinates: Coordinates,
    ) -> NearbySearchResult:
        radius = self.config.radius_in_meters
        types = self.config.default_place_types
        max_res = self.config.max_results_per_location

        with logfire.span(
            "find_nearby_places",
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            radius_meters=radius,
            place_types=types,
        ):
            try:
                geocoding = self.reverse_geocode(coordinates)

                logfire.debug("Searching for nearby places", address=geocoding.address.formatted_address, types=types)

                all_places = self._search_all_place_types(coordinates, radius, types)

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

    def _search_all_place_types(self, coordinates: Coordinates, radius: int, types: list[str]) -> list[PlaceDetails]:
        all_places: list[PlaceDetails] = []

        for place_type in types:
            with logfire.span(f"search_type_{place_type}"):
                try:
                    results = self.client.places_nearby(
                        location=(coordinates.latitude, coordinates.longitude),
                        radius=radius,
                        type=place_type,
                    )

                    places_found = len(results.get("results", []))
                    logfire.debug(f"Found places for type {place_type}", count=places_found)

                    for place in results.get("results", []):
                        place_details = self._parse_place(place, coordinates)
                        all_places.append(place_details)

                except Exception as e:
                    logfire.exception(f"Error searching for type {place_type}", error=str(e))
                    continue

        return all_places

    def _filter_excluded_types(self, places: list[PlaceDetails]) -> list[PlaceDetails]:
        excluded_types = set(self.config.excluded_place_types)
        filtered = []

        for place in places:
            if not any(place_type in excluded_types for place_type in place.types):
                filtered.append(place)
            else:
                logfire.debug(
                    "Filtered out excluded place type",
                    place_id=place.place_id,
                    name=place.name,
                    types=place.types,
                )

        logfire.info("Filtered places by excluded types", original_count=len(places), filtered_count=len(filtered))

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

    @staticmethod
    def _parse_place(place: dict, query_coords: Coordinates) -> PlaceDetails:
        location = place["geometry"]["location"]
        place_coords = Coordinates(latitude=location["lat"], longitude=location["lng"])

        distance = geodesic(
            (query_coords.latitude, query_coords.longitude),
            (place_coords.latitude, place_coords.longitude),
        ).meters

        return PlaceDetails(
            place_id=place["place_id"],
            name=place["name"],
            category=place.get("types", ["unknown"])[0],
            coordinates=place_coords,
            address=place.get("vicinity", ""),
            rating=place.get("rating"),
            user_ratings_total=place.get("user_ratings_total"),
            distance_meters=round(distance, 2),
            vicinity=place.get("vicinity"),
            types=place.get("types", []),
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
