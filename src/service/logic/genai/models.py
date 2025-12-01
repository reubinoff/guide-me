from enum import StrEnum, auto

from pydantic import BaseModel, Field

from service.models.location import PlaceDetails


class VerboseLevel(StrEnum):
    CONCISE = auto()
    BALANCED = auto()
    DETAILED = auto()


class PlaceDetailsAiRequest(BaseModel):
    place_data: PlaceDetails
    verbose_level: VerboseLevel
    recommended_duration_minutes: int


class PlaceDetailsAiResponse(BaseModel):
    summary: str = Field(..., description="Human-friendly overview written for travelers.")
    highlights: list[str] = Field(
        ...,
        description="Bullet list of concrete reasons someone would visit.",
        min_items=1,
    )
    recommended_duration_minutes: int | None = Field(
        None,
        ge=0,
        description="Rough number of minutes a traveler should plan for the visit.",
    )
