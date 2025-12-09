from collections.abc import Sequence

from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.places import PlacesTable
from service.models.location import PlaceDetails


class PlacesDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_new_place(self, place: PlaceDetails) -> PlacesTable:
        place_db = PlacesTable(
            google_place_id=place.place_id,
            name=place.name,
            address=place.address,
            latitude=place.coordinates.latitude,
            longitude=place.coordinates.longitude,
            thumbnail_url=place.thumbnail_url,
        )
        self.session.add(place_db)
        await self.session.commit()
        return place_db

    async def get_place_by_google_place_id(self, google_place_id: str) -> PlacesTable | None:
        result = await self.session.exec(select(PlacesTable).where(PlacesTable.google_place_id == google_place_id))
        return result.first()

    async def get_place_by_id(self, place_id: int) -> PlacesTable | None:
        result = await self.session.exec(select(PlacesTable).where(PlacesTable.id == place_id))
        return result.first()

    async def get_places_by_google_place_ids(self, google_place_ids: list[str]) -> Sequence[PlacesTable]:
        if not google_place_ids:
            return []
        result = await self.session.exec(
            select(PlacesTable).where(col(PlacesTable.google_place_id).in_(google_place_ids))
        )
        return result.all()

    async def filter_existing_places(self, google_place_ids: list[str]) -> list[str]:
        if not google_place_ids:
            return []
        existing_places = await self.session.exec(
            select(PlacesTable.google_place_id).where(col(PlacesTable.google_place_id).in_(google_place_ids))
        )
        existing_ids = set(existing_places.all())
        return [place_id for place_id in google_place_ids if place_id not in existing_ids]

    async def add_new_places_bulk(self, places: list[PlaceDetails]) -> Sequence[PlacesTable]:
        not_existing_google_place_ids = await self.filter_existing_places([place.place_id for place in places])
        if not not_existing_google_place_ids:
            return []
        places_db = [
            PlacesTable(
                google_place_id=place.place_id,
                name=place.name,
                address=place.address,
                latitude=place.coordinates.latitude,
                longitude=place.coordinates.longitude,
                thumbnail_url=place.thumbnail_url,
            )
            for place in places
            if place.place_id in not_existing_google_place_ids
        ]
        self.session.add_all(places_db)
        await self.session.commit()
        fetched_places = await self.get_places_by_google_place_ids(not_existing_google_place_ids)
        return fetched_places
