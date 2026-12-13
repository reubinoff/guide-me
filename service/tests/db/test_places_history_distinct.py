from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from service.config import ENGLISH_LANGUAGE
from service.models.auth import GoogleUserInfo
from service.models.location import Coordinates, PlaceDetails, PlaceProvider


@pytest.mark.asyncio
async def test_history_keeps_distinct_venues_under_repeat_visits(async_service_dal) -> None:
    user = await async_service_dal.users_dal.add_user(
        GoogleUserInfo(
            email="history-distinct@example.com",
            name="History Distinct",
            google_id="history-distinct",
            picture=None,
            email_verified=True,
        )
    )
    places = []
    for i, name in enumerate(["Venue A", "Venue B"], start=1):
        place, _ = await async_service_dal.places_dal.add_new_place(
            PlaceDetails(
                place_id=f"provider-{i}",
                provider=PlaceProvider.GOOGLE,
                name=name,
                category="attraction",
                address=f"{name} street",
                coordinates=Coordinates(latitude=48.2 + i * 0.001, longitude=16.3),
                rating=4.0,
                user_ratings_total=10,
                distance_meters=10,
                vicinity=name,
                types=["point_of_interest"],
                thumbnail_url=None,
            ),
            ENGLISH_LANGUAGE,
        )
        places.append(place)

    # Visit A fifty times, then B once.
    for _ in range(50):
        await async_service_dal.places_history_dal.add_new_place(user.id, places[0].id)
    await async_service_dal.places_history_dal.add_new_place(user.id, places[1].id)

    results = await async_service_dal.places_history_dal.get_places_by_user(
        user.id,
        datetime.now(UTC) - timedelta(days=1),
        count=20,
        language=ENGLISH_LANGUAGE,
    )
    ids = {item.place.id for item in results}
    assert places[0].id in ids
    assert places[1].id in ids
