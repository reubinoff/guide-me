from pydantic import BaseModel, Field


class PlaceResponse(BaseModel):
    place_id: int
    google_place_id: str = Field(description="Google Maps place ID")
    place_name: str
    address: str = Field(description="Place address")
    latitude: float = Field(description="Latitude coordinate")
    longitude: float = Field(description="Longitude coordinate")
    thumbnail_url: str | None = Field(default=None, description="Thumbnail URL")
