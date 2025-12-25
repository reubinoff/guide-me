from pydantic import BaseModel, Field


class PlaceResponse(BaseModel):
    place_id: int
    google_place_id: str = Field(description="Google Maps place ID")
    place_name: str
    address: str = Field(description="Place address")
    latitude: float = Field(description="Latitude coordinate")
    longitude: float = Field(description="Longitude coordinate")
    thumbnail_url: str | None = Field(default=None, description="Thumbnail URL")


class Coordinates(BaseModel):
    latitude: float
    longitude: float


class SinglePlaceResponse(BaseModel):
    """Response model for a single place that matches frontend Place interface."""

    place_id: str = Field(description="Google Maps place ID")
    name: str
    category: str
    coordinates: Coordinates
    address: str
    rating: float
    user_ratings_total: int
    distance_meters: float
    vicinity: str
    types: list[str] = Field(default_factory=list)
    thumbnail_url: str
