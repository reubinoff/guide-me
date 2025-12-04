from sqlmodel import Field

from .base_table import BaseGuideMeTable


class PlacesTable(BaseGuideMeTable, table=True):
    __tablename__ = "places"
    id: int = Field(primary_key=True)
    place_id: str = Field(nullable=False, description="Google Maps place ID")
