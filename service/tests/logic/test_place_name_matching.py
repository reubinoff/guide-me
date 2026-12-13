from __future__ import annotations

from service.logic.places.places_service import PlacesService
from service.models.location import Coordinates, PlaceDetails, PlaceProvider


def _place(name: str, lat: float, lon: float, provider: PlaceProvider = PlaceProvider.GOOGLE) -> PlaceDetails:
    return PlaceDetails(
        place_id=f"{provider}-{name}-{lat}",
        provider=provider,
        name=name,
        category="attraction",
        address=name,
        coordinates=Coordinates(latitude=lat, longitude=lon),
        rating=4.5,
        user_ratings_total=10,
        distance_meters=1,
        vicinity=name,
        types=["point_of_interest"],
        thumbnail_url=None,
    )


def test_nearby_distinct_names_survive_merge() -> None:
    service = PlacesService.__new__(PlacesService)
    service.duplicate_threshold = 50
    google = [_place("Cafe Central", 48.2082, 16.3738)]
    osm = [_place("St. Stephen Cathedral", 48.2083, 16.3739, PlaceProvider.OSM)]
    merged, stats = PlacesService._merge_and_deduplicate(service, google, osm)
    assert len(merged) == 2
    assert stats["duplicates_skipped"] == 0


def test_known_aliases_still_merge() -> None:
    service = PlacesService.__new__(PlacesService)
    service.duplicate_threshold = 50
    google = [_place("Stephansdom", 48.2082, 16.3738)]
    osm = [_place("Stephansdom Cathedral", 48.20825, 16.37385, PlaceProvider.OSM)]
    merged, stats = PlacesService._merge_and_deduplicate(service, google, osm)
    assert len(merged) == 1
    assert stats["duplicates_skipped"] + stats["quality_swaps"] >= 1
