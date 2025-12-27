from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field
from pydantic_extra_types.language_code import LanguageAlpha2

from service.config import get_config


class PlaceProvider(str, Enum):
    """Enum for place data providers."""

    GOOGLE = "google"
    OSM = "osm"


LatitudeType = Annotated[
    float,
    Field(..., ge=-90, le=90, description="Latitude coordinate", title="Latitude"),
]
LongitudeType = Annotated[
    float,
    Field(..., ge=-180, le=180, description="Longitude coordinate", title="Longitude"),
]
RadiusType = Annotated[
    int,
    Field(..., ge=5, le=200, description="Radius in meters", title="Radius"),
]


class Coordinates(BaseModel):
    latitude: LatitudeType
    longitude: LongitudeType


class Address(BaseModel):
    formatted_address: str
    street_number: str | None = None
    street_name: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    postal_code: str | None = None


class PlaceDetails(BaseModel):
    id: int | None = Field(default=None, description="Internal database ID (populated after DB insert)")
    place_id: str = Field(description="Provider-specific place ID")
    provider: PlaceProvider  # Required: GOOGLE or OSM
    name: str
    category: str
    coordinates: Coordinates
    address: str
    rating: float | None = None
    user_ratings_total: int | None = None
    distance_meters: float
    vicinity: str | None = None
    types: list[str] = Field(default_factory=list)
    thumbnail_url: str | None = None


class GeocodingResult(BaseModel):
    coordinates: Coordinates
    address: Address
    place_id: str | None = None


class NearbySearchResult(BaseModel):
    query_location: Coordinates
    query_address: str
    radius_meters: int
    places: list[PlaceDetails]
    total_found: int
    language: LanguageAlpha2 = Field(
        default=get_config().google_maps.default_language,
        description="Language used for results",
    )
    provider_stats: dict[str, int] = Field(
        default_factory=dict,
        description="Number of results from each provider (e.g., {'google': 8, 'osm': 2})",
    )
