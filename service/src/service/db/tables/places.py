from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, UniqueConstraint

from service.models.location import LatitudeType, LongitudeType, PlaceProvider

from .base_table import AuditHistoryBaseTable

if TYPE_CHECKING:
    from .place_translations import PlaceTranslationsTable


class PlacesTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "places"
    __table_args__ = (UniqueConstraint("provider_id", "provider", name="uq_places_provider_id_provider"),)

    id: int = Field(default=None, primary_key=True)
    provider_id: str = Field(nullable=False, index=True)
    provider: PlaceProvider = Field(nullable=False)
    latitude: LatitudeType = Field(nullable=False)
    longitude: LongitudeType = Field(nullable=False)
    thumbnail_url: str | None = Field(nullable=True)

    translations: list["PlaceTranslationsTable"] = Relationship(
        back_populates="place",
        sa_relationship_kwargs={"lazy": "selectin"},  # Eager load translations
    )
