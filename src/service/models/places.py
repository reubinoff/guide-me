from pydantic import BaseModel, Field


class PlaceResponse(BaseModel):
    place_id: int
    place_name: str
    thumbnail_url: str | None = Field(default=None, description="Thumbnail URL")
