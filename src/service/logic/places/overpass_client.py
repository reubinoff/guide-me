import asyncio
import random
from typing import Any

import aiohttp
import logfire

from service.config import get_config
from service.models.location import Coordinates

# Fallback Overpass API endpoints (public mirrors)
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]


class OverpassClient:
    """Client for making requests to the Overpass API (OpenStreetMap)."""

    # Retry configuration
    MAX_RETRIES = 3
    BASE_DELAY = 1.0  # Base delay in seconds for exponential backoff
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self) -> None:
        self.cfg = get_config().overpass
        self.endpoint = self.cfg.endpoint
        # Build list of endpoints to try, starting with configured one
        self.endpoints = self._build_endpoint_list()

    def _build_endpoint_list(self) -> list[str]:
        """Build list of endpoints to try, starting with the configured one."""
        endpoints = [self.endpoint]
        for ep in OVERPASS_ENDPOINTS:
            if ep not in endpoints:
                endpoints.append(ep)
        return endpoints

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

        Uses retry logic with exponential backoff and fallback endpoints
        to handle the frequent 504 Gateway Timeout errors from public mirrors.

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

        return await self._execute_with_retry(query)

    async def _execute_with_retry(self, query: str) -> list[dict[str, Any]]:
        """Execute query with retry logic and endpoint fallback."""
        last_error: Exception | None = None
        last_status: int | None = None

        timeout = aiohttp.ClientTimeout(total=float(self.cfg.timeout))

        for attempt in range(self.MAX_RETRIES):
            # Rotate through endpoints on each attempt
            endpoint = self.endpoints[attempt % len(self.endpoints)]

            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    result = await self._make_request(session, endpoint, query)
                    if result is not None:
                        return result

                    # If result is None, it means we got a retryable error
                    # Continue to next attempt
                    last_status = 0  # Will be overwritten if we have status info

            except aiohttp.ClientError as e:
                last_error = e
                logfire.warning(
                    "Overpass API request failed, will retry",
                    endpoint=endpoint,
                    attempt=attempt + 1,
                    max_retries=self.MAX_RETRIES,
                    error=str(e),
                )

            except Exception as e:
                last_error = e
                logfire.warning(
                    "Unexpected error in Overpass API, will retry",
                    endpoint=endpoint,
                    attempt=attempt + 1,
                    max_retries=self.MAX_RETRIES,
                    error=str(e),
                )

            # Exponential backoff with jitter before next attempt
            if attempt < self.MAX_RETRIES - 1:
                delay = self.BASE_DELAY * (2**attempt) + random.uniform(0, 1)  # noqa: S311
                logfire.debug(
                    "Waiting before retry",
                    delay_seconds=delay,
                    next_endpoint=self.endpoints[(attempt + 1) % len(self.endpoints)],
                )
                await asyncio.sleep(delay)

        # All retries exhausted
        if last_error:
            logfire.exception(
                "Overpass API request failed after all retries",
                error=str(last_error),
            )
        else:
            logfire.error(
                "Overpass API returned error status after all retries",
                last_status=last_status,
            )
        return []

    async def _make_request(
        self,
        session: aiohttp.ClientSession,
        endpoint: str,
        query: str,
    ) -> list[dict[str, Any]] | None:
        """
        Make a single request to an Overpass endpoint.

        Returns:
            List of elements on success, None if should retry, empty list on non-retryable error
        """
        async with session.post(
            endpoint,
            data={"data": query},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        ) as response:
            if response.status == 200:
                data = await response.json()
                elements = data.get("elements", [])

                logfire.info(
                    "Overpass API returned results",
                    endpoint=endpoint,
                    count=len(elements),
                )

                return elements

            error_text = await response.text()

            # Check if this is a retryable error
            if response.status in self.RETRYABLE_STATUS_CODES:
                logfire.warning(
                    "Overpass API returned retryable error",
                    endpoint=endpoint,
                    status_code=response.status,
                    error=error_text[:200],  # Truncate for logging
                )
                # Return None to signal retry
                raise aiohttp.ClientResponseError(
                    response.request_info,
                    response.history,
                    status=response.status,
                    message=f"Retryable status: {response.status}",
                )

            # Non-retryable error (e.g., 400 Bad Request)
            logfire.error(
                "Overpass API error (non-retryable)",
                endpoint=endpoint,
                status_code=response.status,
                error=error_text,
            )
            return []
