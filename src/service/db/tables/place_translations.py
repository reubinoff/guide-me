from typing import TYPE_CHECKING

from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel import Field, Relationship, UniqueConstraint

from .base_table import AuditHistoryBaseTable

if TYPE_CHECKING:
    from .places import PlacesTable


class PlaceTranslationsTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "place_translations"
    __table_args__ = (UniqueConstraint("place_id", "language", name="uq_place_translation_language"),)

    id: int = Field(default=None, primary_key=True)
    place_id: int = Field(
        foreign_key="places.id",
        nullable=False,
        index=True,
        description="Reference to the parent place",
    )
    language: LanguageAlpha2 = Field(
        nullable=False,
        max_length=5,
        index=True,
        description="ISO 639-1 language code (e.g., 'en', 'he', 'es')",
    )
    name: str = Field(nullable=False, description="Place name in this language")
    address: str = Field(nullable=False, description="Address in this language")

    # Relationship back to place
    place: "PlacesTable" = Relationship(back_populates="translations")
