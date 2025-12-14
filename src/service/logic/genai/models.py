from enum import StrEnum, auto
from typing import Literal

from pydantic import BaseModel, Field
from pydantic_extra_types.language_code import LanguageAlpha2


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


class GuideMeEventStreamTextResult(BaseModel):
    type: Literal["text"] = Field(..., description="The type of the event.")
    content: str = Field(..., description="The content of the event.")


class GuideMeEventStreamResult(BaseModel):
    data: GuideMeEventStreamTextResult

    def to_sse(self) -> str:
        return f"data: {self.model_dump_json(exclude_none=True)}\n\n"


class Voices(StrEnum):
    HEBREW = "he-IL-AvriNeural"
    ENGLISH = "en-US-LewisMultilingualNeural"


class Languages(StrEnum):
    HEBREW = "he"
    ENGLISH = "en"


LANGUAGE_VOICES: dict[LanguageAlpha2, str] = {
    LanguageAlpha2(Languages.HEBREW.value): Voices.HEBREW.value,
    LanguageAlpha2(Languages.ENGLISH.value): Voices.ENGLISH.value,
}


class GuideSpeechAiRequest(BaseModel):
    language: Languages = Field(..., description="The language of the guide speech.")
    text: str = Field(..., description="The text to convert to speech.")


class AgentContext(BaseModel):
    place_name: str = Field(..., description="The name of the place.")
    language: str = Field(..., description="The language of the place.")
