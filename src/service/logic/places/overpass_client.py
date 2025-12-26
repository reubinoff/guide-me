from typing import Any

import aiohttp
import logfire

from service.config import get_config
from service.models.location import Coordinates


class OverpassClient:
    """Client for making requests to the Overpass API (OpenStreetMap)."""

    def __init__(self) -> None:
        self.cfg = get_config().overpass
        self.endpoint = self.cfg.endpoint

    def _build_query(
        self,
        coordinates: Coordinates,
        radius: int,
        types: list[str],
    ) -> str:
        """
        Build an Overpass QL query for nearby POIs.

        Args:
            coordinates: Center point for the search
            radius: Search radius in meters
            types: List of OSM tag queries (e.g., "tourism=museum")

        Returns:
            Overpass QL query string
        """
        lat = coordinates.latitude
        lon = coordinates.longitude

        # Build union of all type queries
        type_queries = []
        for osm_type in types:
            # Parse "key=value" format
            if "=" in osm_type:
                key, value = osm_type.split("=", 1)
                type_queries.append(f'node["{key}"="{value}"](around:{radius},{lat},{lon});')
                type_queries.append(f'way["{key}"="{value}"](around:{radius},{lat},{lon});')
            else:
                # Handle key-only queries
                type_queries.append(f'node["{osm_type}"](around:{radius},{lat},{lon});')
                type_queries.append(f'way["{osm_type}"](around:{radius},{lat},{lon});')

        union_query = "\n  ".join(type_queries)

        query = f"""
            [out:json][timeout:{self.cfg.timeout}];
            (
            {union_query}
            );
            out center tags {self.cfg.max_results};
            """
        return query.strip()

    @logfire.instrument("overpass_api_search_nearby")
    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: int,
        types: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Search for nearby places using Overpass API.

        Args:
            coordinates: Center point for the search
            radius: Search radius in meters
            types: Optional list of OSM tag queries, defaults to config

        Returns:
            List of OSM elements with their tags and locations
        """
        if types is None:
            types = self.cfg.included_types

        query = self._build_query(coordinates, radius, types)

        logfire.debug(
            "Overpass API request",
            lat=coordinates.latitude,
            lng=coordinates.longitude,
            radius=radius,
            types_count=len(types),
        )

        try:
            timeout = aiohttp.ClientTimeout(total=float(self.cfg.timeout))
            async with (
                aiohttp.ClientSession(timeout=timeout) as session,
                session.post(
                    self.endpoint,
                    data={"data": query},
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                ) as response,
            ):
                if response.status != 200:
                    error_text = await response.text()
                    logfire.error(
                        "Overpass API error",
                        status_code=response.status,
                        error=error_text,
                    )
                    return []

                data = await response.json()
                elements = data.get("elements", [])

                logfire.info(
                    "Overpass API returned results",
                    count=len(elements),
                )

                return elements

        except aiohttp.ClientError as e:
            logfire.exception("Overpass API request failed", error=str(e))
            return []
        except Exception as e:
            logfire.exception("Unexpected error in Overpass API", error=str(e))
            return []
