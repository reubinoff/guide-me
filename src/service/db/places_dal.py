from sqlmodel import select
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
        )
        self.session.add(place_db)
        await self.session.commit()
        return place_db

    async def get_place_by_google_place_id(self, google_place_id: str) -> PlacesTable | None:
        result = await self.session.exec(select(PlacesTable).where(PlacesTable.google_place_id == google_place_id))
        return result.first()
