import re

import aiohttp
import pytest
from aioresponses import aioresponses

from service.logic.places.nominatim_service import (
    NOMINATIM_URL,
    NominatimService,
    get_nominatim_service,
)

URL_PATTERN = re.compile(rf"{NOMINATIM_URL}\?.*")


@pytest.fixture
def nominatim() -> NominatimService:
    return NominatimService()


class TestNominatimReverseGeocodeSuccess:
    async def test_returns_display_name_on_success(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, payload={"display_name": "Stephansplatz, Vienna, Austria"})
            result = await nominatim._reverse_geocode_with_retry(48.208, 16.373)
        assert result == "Stephansplatz, Vienna, Austria"

    async def test_returns_none_when_no_display_name(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, payload={"address": {"city": "Vienna"}})
            result = await nominatim._reverse_geocode_with_retry(48.208, 16.373)
        assert result is None


class TestNominatimReverseGeocodeErrors:
    async def test_non_200_returns_none(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, status=500, body="Internal Server Error")
            result = await nominatim._reverse_geocode_with_retry(48.208, 16.373)
        assert result is None

    async def test_429_retries_and_eventually_raises(self, nominatim: NominatimService):
        """429 on all 3 attempts exhausts retries and re-raises RateLimitError."""
        from service.logic.places.nominatim_service import RateLimitError

        with aioresponses() as m:
            m.get(URL_PATTERN, status=429, body="Too Many Requests", repeat=True)
            with pytest.raises(RateLimitError):
                await nominatim._reverse_geocode_with_retry(48.208, 16.373)


class TestNominatimReverseGeocodeWithRetry:
    async def test_rate_limit_exhausted_returns_none(self, nominatim: NominatimService):
        """After all retry attempts exhausted on 429, reverse_geocode returns None."""
        with aioresponses() as m:
            m.get(URL_PATTERN, status=429, body="Too Many Requests", repeat=True)
            result = await nominatim.reverse_geocode(48.208, 16.373)
        assert result is None

    async def test_client_error_returns_none(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, exception=aiohttp.ClientConnectionError("connection refused"))
            result = await nominatim.reverse_geocode(48.208, 16.373)
        assert result is None

    async def test_generic_exception_returns_none(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, exception=RuntimeError("unexpected"))
            result = await nominatim.reverse_geocode(48.208, 16.373)
        assert result is None

    async def test_success_through_public_method(self, nominatim: NominatimService):
        with aioresponses() as m:
            m.get(URL_PATTERN, payload={"display_name": "Ringstrasse, Vienna"})
            result = await nominatim.reverse_geocode(48.208, 16.373)
        assert result == "Ringstrasse, Vienna"


class TestNominatimSingleton:
    def test_get_nominatim_service_returns_same_instance(self):
        import service.logic.places.nominatim_service as mod

        mod._nominatim_service = None
        svc1 = get_nominatim_service()
        svc2 = get_nominatim_service()
        assert svc1 is svc2
        mod._nominatim_service = None
