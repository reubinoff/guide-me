from sqlmodel import Field

from service.models.location import LatitudeType, LongitudeType

from .base_table import BaseGuideMeTable


class PlacesTable(BaseGuideMeTable, table=True):
    __tablename__ = "places"
    id: int = Field(primary_key=True)
    google_place_id: str = Field(nullable=False, description="Google Maps place ID", unique=True, index=True)
    name: str = Field(nullable=False, description="Name")
    address: str = Field(nullable=False, description="Address")
    latitude: LatitudeType = Field(nullable=False, description="Latitude")
    longitude: LongitudeType = Field(nullable=False, description="Longitude")
    thumbnail_url: str | None = Field(nullable=True, description="Thumbnail URL")
