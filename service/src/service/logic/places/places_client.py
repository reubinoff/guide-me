from typing import Any

import aiohttp
import logfire
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config
from service.logic.places.models import (
    PlaceDetailsHeaders,
    SearchNearbyHeaders,
    SearchNearbyRequest,
)
from service.models.location import Coordinates
from service.utils.language import language_alpha2_to_google_code

_places_client_session: aiohttp.ClientSession | None = None


def _get_places_client_session() -> aiohttp.ClientSession:
    global _places_client_session  # noqa: PLW0603
    if _places_client_session is None or _places_client_session.closed or _places_client_session.loop.is_closed():
        timeout = aiohttp.ClientTimeout(total=30.0)
        _places_client_session = aiohttp.ClientSession(timeout=timeout)
    return _places_client_session


class PlacesClient:
    BASE_URL = "https://places.googleapis.com/v1"
    GEOCODING_URL = "https://maps.googleapis.com/maps/api/geocode/json"

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def _make_request(
        self,
        method: str,
        url: str,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
        error_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            session = _get_places_client_session()
            if method.upper() == "GET":
                async with session.get(url, headers=headers, params=params) as response:
                    return await self._handle_response(response, error_context)
            if method.upper() == "POST":
                async with session.post(url, json=json_body, headers=headers, params=params) as response:
                    return await self._handle_response(response, error_context)
            raise ValueError(f"Unsupported HTTP method: {method}")

        except aiohttp.ClientResponseError as e:
            logfire.exception("HTTP error from Places API", status_code=e.status, error=str(e))
            raise
        except aiohttp.ClientError as e:
            logfire.exception("Request error from Places API", error=str(e))
            raise
        except Exception as e:
            logfire.exception("Unexpected error in Places API", error=str(e))
            raise

    @staticmethod
    async def _handle_response(
        response: aiohttp.ClientResponse, error_context: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if response.status != 200:
            error_text = await response.text()
            logfire.error(
                "Places API returned error",
                status_code=response.status,
                error_body=error_text,
                **(error_context or {}),
            )
            response.raise_for_status()

        data: dict[str, Any] = await response.json()
        return data

    @logfire.instrument("places_api_search_nearby")
    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: int,
        included_types: list[str],
        excluded_types: set[str],
        max_results: int = 20,
        language_code: str | None = None,
    ) -> dict[str, Any]:
        logfire.info("Starting search nearby", types_count=len(included_types), radius=radius, language=language_code)

        request = SearchNearbyRequest.from_coordinates(
            coordinates=coordinates,
            radius=radius,
            included_types=included_types,
            excluded_types=excluded_types,
            max_results=max_results,
            language_code=language_code,
        )

        headers = SearchNearbyHeaders(
            api_key=self.api_key,
        )

        request_body = request.model_dump(by_alias=True, exclude_none=True)

        logfire.debug("Places API request", request_body=request_body, types=included_types)

        result = await self._make_request(
            method="POST",
            url=f"{self.BASE_URL}/places:searchNearby",
            headers=headers.to_dict(),
            json_body=request_body,
            error_context={"request_body": request_body},
        )

        places_data = result.get("places", [])
        logfire.info("Places API returned results", count=len(places_data), types=included_types)

        return result

    @logfire.instrument("places_api_get_details")
    async def get_place_details(
        self,
        place_id: str,
        fields: list[str] | None = None,
        language_code: LanguageAlpha2 = get_config().google_maps.default_language,
    ) -> dict[str, Any]:
        google_language = language_alpha2_to_google_code(language_code)
        if fields is None:
            fields = ["id", "displayName", "photos"]

        logfire.info("Getting place details", place_id=place_id, fields=fields, language=google_language)

        headers = PlaceDetailsHeaders(
            api_key=self.api_key,
            field_mask=",".join(fields),
        )

        url = f"{self.BASE_URL}/{place_id}"

        if google_language:
            url = f"{url}?languageCode={google_language}"

        logfire.debug("Places API Place Details request", place_id=place_id, fields=fields)

        result = await self._make_request(
            method="GET",
            url=url,
            headers=headers.to_dict(),
            error_context={"place_id": place_id},
        )

        logfire.info("Places API Place Details returned successfully", place_id=place_id)

        return result

    @logfire.instrument("geocoding_api_reverse_geocode")
    async def reverse_geocode(self, coordinates: Coordinates, language_code: str | None = None) -> dict[str, Any]:
        logfire.info(
            "Starting reverse geocoding",
            lat=coordinates.latitude,
            lng=coordinates.longitude,
            language=language_code,
        )

        params = {
            "latlng": f"{coordinates.latitude},{coordinates.longitude}",
            "key": self.api_key,
        }

        if language_code:
            params["language"] = language_code

        result = await self._make_request(
            method="GET",
            url=self.GEOCODING_URL,
            params=params,
            error_context={"lat": coordinates.latitude, "lng": coordinates.longitude},
        )

        if result.get("status") != "OK":
            logfire.error("Geocoding API error status", status=result.get("status"), result=result)
            raise ValueError(f"Geocoding API error: {result.get('status')}")

        logfire.info("Reverse geocoding successful", results_count=len(result.get("results", [])))

        return result

    def get_photo_url(self, photo_name: str, max_width: int = 400, max_height: int | None = None) -> str:
        params = [f"maxWidthPx={max_width}"]
        if max_height:
            params.append(f"maxHeightPx={max_height}")

        query_string = "&".join(params)
        return f"{self.BASE_URL}/{photo_name}/media?{query_string}&key={self.api_key}"
