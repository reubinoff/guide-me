import aiohttp
import logfire

from src.service.logic.places.models import (
    PlaceDetailsHeaders,
    SearchNearbyHeaders,
    SearchNearbyRequest,
)
from src.service.models.location import Coordinates


class PlacesClient:
    BASE_URL = "https://places.googleapis.com/v1"
    GEOCODING_URL = "https://maps.googleapis.com/maps/api/geocode/json"

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def _make_request(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        json_body: dict | None = None,
        error_context: dict | None = None,
    ) -> dict:
        try:
            timeout = aiohttp.ClientTimeout(total=30.0)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                if method.upper() == "GET":
                    async with session.get(url, headers=headers) as response:
                        return await self._handle_response(response, error_context)
                elif method.upper() == "POST":
                    async with session.post(url, json=json_body, headers=headers) as response:
                        return await self._handle_response(response, error_context)
                else:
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
    async def _handle_response(response: aiohttp.ClientResponse, error_context: dict | None = None) -> dict:
        if response.status != 200:
            error_text = await response.text()
            log_context = {"status_code": response.status, "error_body": error_text}
            if error_context:
                log_context.update(error_context)
            logfire.error("Places API returned error", **log_context)
            response.raise_for_status()

        return await response.json()

    @logfire.instrument("places_api_search_nearby")
    async def search_nearby(
        self,
        coordinates: Coordinates,
        radius: int,
        included_types: list[str],
        excluded_types: set[str],
        max_results: int = 20,
    ) -> dict:
        logfire.info("Starting search nearby", types_count=len(included_types), radius=radius)

        request = SearchNearbyRequest.from_coordinates(
            coordinates=coordinates,
            radius=radius,
            included_types=included_types,
            excluded_types=excluded_types,
            max_results=max_results,
        )

        headers = SearchNearbyHeaders(
            api_key=self.api_key,
        )

        request_body = request.model_dump(by_alias=True, exclude_none=True)

        logfire.debug("Places API (New) request", request_body=request_body, types=included_types)

        result = await self._make_request(
            method="POST",
            url=f"{self.BASE_URL}/places:searchNearby",
            headers=headers.to_dict(),
            json_body=request_body,
            error_context={"request_body": request_body},
        )

        places_data = result.get("places", [])
        logfire.info("Places API (New) returned results", count=len(places_data), types=included_types)

        return result

    @logfire.instrument("places_api_get_details")
    async def get_place_details(self, place_id: str, fields: list[str] | None = None) -> dict:
        if fields is None:
            fields = ["id", "displayName", "photos"]

        logfire.info("Getting place details", place_id=place_id, fields=fields)

        headers = PlaceDetailsHeaders(
            api_key=self.api_key,
            field_mask=",".join(fields),
        )

        url = f"{self.BASE_URL}/{place_id}"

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
    async def reverse_geocode(self, coordinates: Coordinates) -> dict:
        logfire.info("Starting reverse geocoding", lat=coordinates.latitude, lng=coordinates.longitude)

        params = {
            "latlng": f"{coordinates.latitude},{coordinates.longitude}",
            "key": self.api_key,
        }

        try:
            timeout = aiohttp.ClientTimeout(total=30.0)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(self.GEOCODING_URL, params=params) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logfire.error(
                            "Geocoding API returned error",
                            status_code=response.status,
                            error_body=error_text,
                            lat=coordinates.latitude,
                            lng=coordinates.longitude,
                        )
                        response.raise_for_status()

                    result = await response.json()

                    if result.get("status") != "OK":
                        logfire.error("Geocoding API error status", status=result.get("status"), result=result)
                        raise ValueError(f"Geocoding API error: {result.get('status')}")

                    logfire.info("Reverse geocoding successful", results_count=len(result.get("results", [])))

                    return result

        except aiohttp.ClientResponseError as e:
            logfire.exception("HTTP error from Geocoding API", status_code=e.status, error=str(e))
            raise
        except aiohttp.ClientError as e:
            logfire.exception("Request error from Geocoding API", error=str(e))
            raise
        except Exception as e:
            logfire.exception("Unexpected error in Geocoding API", error=str(e))
            raise

    def get_photo_url(self, photo_name: str, max_width: int = 400, max_height: int | None = None) -> str:
        params = [f"maxWidthPx={max_width}"]
        if max_height:
            params.append(f"maxHeightPx={max_height}")

        query_string = "&".join(params)
        return f"{self.BASE_URL}/{photo_name}/media?{query_string}&key={self.api_key}"
