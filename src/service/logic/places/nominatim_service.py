import aiohttp
import logfire

from service.utils.cache import alru_cache

# Nominatim user agent policy requires identifying the application
HEADERS = {"User-Agent": "GuideMe/1.0 (https://github.com/guide-me; contact@guide-me.com) aiohttp/3.0"}

# Cache TTL: 7 days (addresses don't change often)
CACHE_TTL = 60 * 60 * 24 * 7

# Nominatim API URL
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"


class NominatimService:
    """Service for reverse geocoding using OpenStreetMap Nominatim API."""

    @alru_cache(ttl=CACHE_TTL, maxsize=500)
    async def reverse_geocode(self, lat: float, lon: float) -> str | None:
        """
        Reverse geocode coordinates to an address string using Nominatim.

        Args:
            lat: Latitude coordinate
            lon: Longitude coordinate

        Returns:
            Formatted address string or None if not found
        """
        params = {
            "lat": lat,
            "lon": lon,
            "format": "json",
            "addressdetails": 1,
            "zoom": 18,  # Street level detail
        }

        try:
            async with (
                aiohttp.ClientSession() as session,
                session.get(NOMINATIM_URL, params=params, headers=HEADERS) as response,
            ):
                if response.status != 200:
                    logfire.warn(
                        "Nominatim API error",
                        status=response.status,
                        lat=lat,
                        lon=lon,
                    )
                    return None

                data = await response.json()

                # Get the display_name which is the formatted address
                display_name = data.get("display_name")
                if display_name:
                    logfire.debug(
                        "Nominatim reverse geocode successful",
                        lat=lat,
                        lon=lon,
                        address=display_name,
                    )
                    return display_name

                return None

        except aiohttp.ClientError as e:
            logfire.exception("Nominatim request failed", error=str(e))
        except Exception as e:
            logfire.exception("Unexpected error during Nominatim reverse geocode", error=str(e))

        return None


# Singleton instance for dependency injection
_nominatim_service: NominatimService | None = None


def get_nominatim_service() -> NominatimService:
    """Get singleton NominatimService instance."""
    global _nominatim_service  # noqa: PLW0603
    if _nominatim_service is None:
        _nominatim_service = NominatimService()
    return _nominatim_service
