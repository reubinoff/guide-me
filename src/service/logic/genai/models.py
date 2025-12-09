from enum import StrEnum, auto

from pydantic import BaseModel, Field


class VerboseLevel(StrEnum):
    CONCISE = auto()
    BALANCED = auto()
    DETAILED = auto()


class PlaceDetailsAiRequest(BaseModel):
    place_name: str = Field(..., description="The name of the place.")
    place_address: str = Field(..., description="The address of the place.")
    verbose_level: VerboseLevel = Field(..., description="The verbosity level of the response.")
    recommended_duration_minutes: int = Field(
        default=2,
        ge=1,
        le=5,
        description="The recommended duration of the place in minutes.",
    )


class PlaceDetailsAiResponse(BaseModel):
    summary: str = Field(..., description="Human-friendly overview written for travelers.")
    highlights: list[str] = Field(
        ...,
        description="Bullet list of concrete reasons someone would visit.",
        min_length=1,
    )
    guide: str = Field(
        ..., description="The guide that the tourist guide should speak in front of the group of tourists."
    )
    guide_duration_minutes: int = Field(..., description="The estimated duration of the guide in minutes.")
