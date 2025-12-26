import asyncio
from typing import Any

import logfire
from geopy.distance import geodesic

from service.config import get_config
from service.logic.places.base_provider import BasePlacesProvider
from service.logic.places.nominatim_service import NominatimService, get_nominatim_service
from service.logic.places.overpass_client import OverpassClient
from service.logic.places.wikimedia_service import WikimediaService, get_wikimedia_service
from service.models.location import Coordinates, PlaceDetails, PlaceProvider, RadiusType


class OverpassService(BasePlacesProvider):
    """Service for fetching places from OpenStreetMap via Overpass API."""

    def __init__(
        self,
        wikimedia_service: WikimediaService | None = None,
        nominatim_service: NominatimService | None = None,
    ) -> None:
        self.cfg = get_config().overpass
        self.client = OverpassClient()
        self.wikimedia_service = wikimedia_service or get_wikimedia_service()
        self.nominatim_service = nominatim_service or get_nominatim_service()

        logfire.info(
            "OverpassService initialized",
            enabled=self.cfg.enabled,
            max_results=self.cfg.max_results,
        )

    @property
    def provider_name(self) -> str:
        return PlaceProvider.OSM.value

    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: RadiusType,
        language_code: str | None = None,
    ) -> list[PlaceDetails]:
        """
        Search for nearby places using Overpass API.

        WARNING: OSM/Overpass does not support runtime language filtering.
        Place names are returned in their native language from the OSM database.
        This differs from Google Places which returns translated names.
        The language_code parameter is accepted for interface compatibility but ignored.

        Args:
            coordinates: The center point for the search
            radius: Search radius in meters
            language_code: Ignored for OSM. Kept for interface compatibility.

        Returns:
            List of PlaceDetails with names in their original language.
        """
        if not self.cfg.enabled:
            logfire.debug("Overpass API is disabled, returning empty results")
            return []

        with logfire.span(
            "overpass_search_nearby",
            latitude=coordinates.latitude,
            longitude=coordinates.longitude,
            radius=radius,
        ):
            elements = await self.client.search_nearby(coordinates, radius)

            parsed_results = await asyncio.gather(*[self._parse_element(element, coordinates) for element in elements])
            places = [place for place in parsed_results if place]

            # Sort by distance
            places.sort(key=lambda p: p.distance_meters)

            # Deduplicate by name (keep closest one since list is sorted by distance)
            seen_names: set[str] = set()
            unique_places: list[PlaceDetails] = []
            for place in places:
                if place.name not in seen_names:
                    seen_names.add(place.name)
                    unique_places.append(place)

            # Limit results
            limited = unique_places[: self.cfg.max_results]

            logfire.info(
                "Overpass search completed",
                total_found=len(places),
                unique_places=len(unique_places),
                returned=len(limited),
            )

            return limited

    async def _parse_element(
        self,
        element: dict[str, Any],
        query_coords: Coordinates,
    ) -> PlaceDetails | None:
        """Parse an OSM element into PlaceDetails."""
        tags = element.get("tags", {})

        # Get name - required field
        name = tags.get("name")
        if not name:
            # Try alternative name fields
            name = tags.get("name:en") or tags.get("alt_name")
            if not name:
                return None

        # Get coordinates
        # For nodes, lat/lon are direct attributes
        # For ways, we use the 'center' from the query output
        if element.get("type") == "node":
            lat = element.get("lat")
            lon = element.get("lon")
        else:
            # Way/relation - use center
            center = element.get("center", {})
            lat = center.get("lat") or element.get("lat")
            lon = center.get("lon") or element.get("lon")

        if lat is None or lon is None:
            return None

        place_coords = Coordinates(latitude=lat, longitude=lon)

        # Calculate distance
        distance = geodesic(
            (query_coords.latitude, query_coords.longitude),
            (place_coords.latitude, place_coords.longitude),
        ).meters

        # Determine category from tags
        category = self._determine_category(tags)

        # Build types list from relevant tags
        types = self._extract_types(tags)

        # Build address from OSM tags
        address = self._build_address(tags)

        # Fallback: reverse geocode if no address found
        if not address:
            address = await self.nominatim_service.reverse_geocode(lat, lon) or ""

        # OSM ID as place_id (prefixed to avoid collision with Google IDs)
        osm_id = f"osm_{element.get('type', 'node')}_{element.get('id', '')}"

        # Try to get thumbnail from OSM tags (wikimedia_commons, wikidata, etc.)
        thumbnail_url = await self.wikimedia_service.get_thumbnail_from_osm_tags(tags)

        # Fallback: search Wikipedia by place name if no thumbnail found
        if not thumbnail_url and name:
            thumbnail_url = await self._search_wikipedia_thumbnail(name)

        return PlaceDetails(
            place_id=osm_id,
            provider=PlaceProvider.OSM,
            name=name,
            category=category,
            coordinates=place_coords,
            address=address,
            rating=None,  # OSM doesn't have ratings
            user_ratings_total=None,
            distance_meters=round(distance, 2),
            vicinity=address,
            types=types,
            thumbnail_url=thumbnail_url,
        )

    @staticmethod
    def _determine_category(tags: dict[str, Any]) -> str:
        """Determine the primary category from OSM tags."""
        # Priority order for categories
        category_keys = ["tourism", "historic", "amenity", "leisure", "building"]

        for key in category_keys:
            if key in tags:
                return f"{key}:{tags[key]}"

        return "place"

    @staticmethod
    def _extract_types(tags: dict[str, Any]) -> list[str]:
        """Extract relevant type tags for the place."""
        relevant_keys = ["tourism", "historic", "amenity", "leisure", "building", "heritage"]
        return [f"{key}={tags[key]}" for key in relevant_keys if key in tags]

    @staticmethod
    def _build_address(tags: dict[str, Any]) -> str:
        """Build a formatted address from OSM address tags."""
        parts = []

        # OSM address tags
        if tags.get("addr:housenumber") and tags.get("addr:street"):
            parts.append(f"{tags['addr:housenumber']} {tags['addr:street']}")
        elif tags.get("addr:street"):
            parts.append(tags["addr:street"])

        if tags.get("addr:city"):
            parts.append(tags["addr:city"])

        if tags.get("addr:postcode"):
            parts.append(tags["addr:postcode"])

        if tags.get("addr:country"):
            parts.append(tags["addr:country"])

        if parts:
            return ", ".join(parts)

        # Fallback to locality or place name
        return tags.get("addr:full", "")

    async def _search_wikipedia_thumbnail(self, place_name: str, language: str = "en") -> str | None:
        """Fallback: search Wikipedia by place name and get thumbnail from first result."""
        titles = await self.wikimedia_service.search_titles(place_name, language)
        if titles:
            return await self.wikimedia_service.get_wikipedia_page_thumbnail(titles[0], language)
        return None
