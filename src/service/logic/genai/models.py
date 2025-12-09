from enum import StrEnum, auto

from pydantic import BaseModel, Field


class VerboseLevel(StrEnum):
    CONCISE = auto()
    BALANCED = auto()
    DETAILED = auto()


class PlaceDetailsAiRequest(BaseModel):
    google_place_id: str = Field(..., description="The Google Maps place ID.")


class PlaceDetailsAiResponse(BaseModel):
    summary: str = Field(..., description="Human-friendly overview written for travelers.")
    highlights: list[str] = Field(
        ...,
        description="Bullet list of concrete reasons someone would visit.",
        min_length=1,
    )
