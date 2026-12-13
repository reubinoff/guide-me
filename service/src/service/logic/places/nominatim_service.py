import aiohttp
import logfire
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from service.utils.cache import alru_cache

# Nominatim user agent policy requires identifying the application
HEADERS = {"User-Agent": "GuideMe/1.0 (https://github.com/guide-me; contact@guide-me.com) aiohttp/3.0"}

# Cache TTL: 7 days (addresses don't change often)
CACHE_TTL = 60 * 60 * 24 * 7

# Nominatim API URL
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"

_nominatim_session: aiohttp.ClientSession | None = None


def _get_nominatim_session() -> aiohttp.ClientSession:
    global _nominatim_session  # noqa: PLW0603
    if _nominatim_session is None or _nominatim_session.closed or _nominatim_session.loop.is_closed():
        timeout = aiohttp.ClientTimeout(total=30.0)
        _nominatim_session = aiohttp.ClientSession(timeout=timeout)
    return _nominatim_session


class RateLimitError(Exception):
    """Raised when API returns 429 Too Many Requests."""

    pass


class NominatimService:
    """Service for reverse geocoding using OpenStreetMap Nominatim API."""

    @retry(
        retry=retry_if_exception_type(RateLimitError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    async def _reverse_geocode_with_retry(self, lat: float, lon: float) -> str | None:
        """
        Internal method that performs the actual API call with retry logic.
        """
        params: dict[str, str | float | int] = {
            "lat": lat,
            "lon": lon,
            "format": "json",
            "addressdetails": 1,
            "zoom": 18,  # Street level detail
        }

        session = _get_nominatim_session()
        async with session.get(NOMINATIM_URL, params=params, headers=HEADERS) as response:
            if response.status == 429:
                logfire.warn(
                    "Nominatim rate limit hit, will retry",
                    status=response.status,
                    lat=lat,
                    lon=lon,
                )
                raise RateLimitError("Nominatim API rate limit exceeded")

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
            display_name: str | None = data.get("display_name")
            if display_name:
                logfire.debug(
                    "Nominatim reverse geocode successful",
                    lat=lat,
                    lon=lon,
                    address=display_name,
                )
                return display_name

            return None

    @alru_cache(ttl=CACHE_TTL, maxsize=500)
    async def reverse_geocode(self, lat: float, lon: float) -> str | None:
        """
        Reverse geocode coordinates to an address string using Nominatim.
        Implements retry logic with exponential backoff for rate limit errors (429).

        """
        try:
            return await self._reverse_geocode_with_retry(lat, lon)
        except RateLimitError:
            logfire.error(
                "Nominatim rate limit exceeded after all retries",
                lat=lat,
                lon=lon,
            )
            return None
        except aiohttp.ClientError:
            logfire.exception("Nominatim request failed")
            return None
        except Exception:
            logfire.exception("Unexpected error during Nominatim reverse geocode")
            return None


# Singleton instance for dependency injection
_nominatim_service: NominatimService | None = None


def get_nominatim_service() -> NominatimService:
    """Get singleton NominatimService instance."""
    global _nominatim_service  # noqa: PLW0603
    if _nominatim_service is None:
        _nominatim_service = NominatimService()
    return _nominatim_service
