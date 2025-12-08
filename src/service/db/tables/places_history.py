from datetime import datetime

from sqlmodel import Field

from .base_table import BaseGuideMeTable, DefaultFieldType


class PlacesHistoryTable(BaseGuideMeTable, table=True):
    __tablename__ = "places_history"
    id: int = Field(primary_key=True)
    created_at: datetime | None = DefaultFieldType
    user_id: int = Field(nullable=False, foreign_key="users.id", description="User ID")
    google_place_id: str = Field(nullable=False, description="Google Maps place ID")
