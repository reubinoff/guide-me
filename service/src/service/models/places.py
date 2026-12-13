from pydantic import BaseModel, Field

from service.models.location import PlaceProvider


class PlaceResponse(BaseModel):
    place_id: int
    provider_id: str = Field(description="Provider-specific place ID")
    provider: str = Field(default="google", description="Place data provider (google or osm)")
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

    place_id: int = Field(description="Internal database place ID")
    provider_id: str = Field(description="Provider-specific place ID")
    provider: PlaceProvider = Field(default=PlaceProvider.GOOGLE, description="Place data provider")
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


class SpeechReadiness(BaseModel):
    ready: bool
