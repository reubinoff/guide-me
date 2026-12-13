from __future__ import annotations

import pytest

from service.logic.places.places_service import PlacesService
from service.models.exceptions import GeocodingError, PlacesSearchError
from service.models.location import Coordinates


@pytest.mark.asyncio
async def test_nearby_continues_when_geocoding_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    service = PlacesService()

    async def boom(*args, **kwargs):
        raise GeocodingError("nope")

    async def empty(*args, **kwargs):
        return []

    monkeypatch.setattr(service.google_service, "reverse_geocode", boom)
    monkeypatch.setattr(service, "_fetch_google_places", empty)
    monkeypatch.setattr(service, "_fetch_overpass_places", empty)

    result = await service.find_nearby_places(Coordinates(latitude=48.2, longitude=16.3), "en")  # type: ignore[arg-type]
    assert result.places == []
    assert "48.2" in result.query_address


@pytest.mark.asyncio
async def test_nearby_provider_outage_is_not_empty_success(monkeypatch: pytest.MonkeyPatch) -> None:
    service = PlacesService()

    async def ok_geo(*args, **kwargs):
        from service.models.location import Address, GeocodingResult

        return GeocodingResult(
            coordinates=Coordinates(latitude=48.2, longitude=16.3),
            address=Address(formatted_address="Vienna"),
            place_id="x",
        )

    async def fail(*args, **kwargs):
        raise RuntimeError("provider down")

    monkeypatch.setattr(service.google_service, "reverse_geocode", ok_geo)
    monkeypatch.setattr(service, "_fetch_google_places", fail)
    monkeypatch.setattr(service, "_fetch_overpass_places", fail)

    with pytest.raises(PlacesSearchError):
        await service.find_nearby_places(Coordinates(latitude=48.2, longitude=16.3), "en")  # type: ignore[arg-type]
