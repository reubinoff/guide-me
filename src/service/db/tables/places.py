from typing import TYPE_CHECKING

from sqlalchemy import String
from sqlmodel import Field, Relationship, UniqueConstraint

from service.models.location import LatitudeType, LongitudeType, PlaceProvider

from .base_table import AuditHistoryBaseTable

if TYPE_CHECKING:
    from .place_translations import PlaceTranslationsTable


class PlacesTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "places"
    __table_args__ = (UniqueConstraint("provider_id", "provider", name="uq_places_provider_id_provider"),)

    id: int = Field(primary_key=True)
    provider_id: str = Field(
        nullable=False,
        description="Provider-specific place ID (Google place ID or OSM node/way ID)",
        index=True,
    )
    provider: PlaceProvider = Field(
        default=PlaceProvider.GOOGLE,
        sa_type=String,
        description="Place data provider (google or osm)",
    )
    latitude: LatitudeType = Field(nullable=False, description="Latitude")
    longitude: LongitudeType = Field(nullable=False, description="Longitude")
    thumbnail_url: str | None = Field(nullable=True, description="Thumbnail URL")

    translations: list["PlaceTranslationsTable"] = Relationship(
        back_populates="place",
        sa_relationship_kwargs={"lazy": "selectin"},  # Eager load translations
    )
