from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship

from service.models.location import LatitudeType, LongitudeType

from .base_table import AuditHistoryBaseTable

if TYPE_CHECKING:
    from .place_translations import PlaceTranslationsTable


class PlacesTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "places"

    id: int = Field(primary_key=True)
    google_place_id: str = Field(
        nullable=False,
        description="Google Maps place ID",
        unique=True,
        index=True,
    )
    latitude: LatitudeType = Field(nullable=False, description="Latitude")
    longitude: LongitudeType = Field(nullable=False, description="Longitude")
    thumbnail_url: str | None = Field(nullable=True, description="Thumbnail URL")

    translations: list["PlaceTranslationsTable"] = Relationship(
        back_populates="place",
        sa_relationship_kwargs={"lazy": "selectin"},  # Eager load translations
    )
