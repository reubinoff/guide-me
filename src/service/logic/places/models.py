from typing import Literal

from pydantic import BaseModel, Field

from service.models.location import Coordinates


class CircleLocation(BaseModel):
    center: dict[str, float]
    radius: float


class LocationRestriction(BaseModel):
    circle: CircleLocation


class SearchNearbyRequest(BaseModel):
    included_types: list[str] = Field(serialization_alias="includedTypes")
    excluded_types: list[str] = Field(serialization_alias="excludedTypes")
    max_result_count: int = Field(serialization_alias="maxResultCount", ge=1, le=20)
    location_restriction: LocationRestriction = Field(
        serialization_alias="locationRestriction"
    )
    rank_preference: Literal["DISTANCE", "POPULARITY"] = Field(
        serialization_alias="rankPreference", default="DISTANCE"
    )

    @classmethod
    def from_coordinates(
        cls,
        coordinates: Coordinates,
        radius: int,
        included_types: list[str],
        excluded_types: set[str],
        max_results: int = 20,
    ) -> "SearchNearbyRequest":
        return cls(
            included_types=included_types,
            excluded_types=list(excluded_types),
            max_result_count=max_results,
            location_restriction=LocationRestriction(
                circle=CircleLocation(
                    center={
                        "latitude": coordinates.latitude,
                        "longitude": coordinates.longitude,
                    },
                    radius=float(radius),
                )
            ),
        )


class PlacesAPIHeaders(BaseModel):
    content_type: str = Field(
        serialization_alias="Content-Type", default="application/json"
    )
    api_key: str = Field(serialization_alias="X-Goog-Api-Key")
    field_mask: str = Field(serialization_alias="X-Goog-FieldMask")

    def to_dict(self) -> dict[str, str]:
        return self.model_dump(by_alias=True, exclude_none=True)


class SearchNearbyHeaders(PlacesAPIHeaders):
    field_mask: str = Field(
        serialization_alias="X-Goog-FieldMask",
        default=(
            "places.id,places.displayName,places.formattedAddress,"
            "places.location,places.rating,places.userRatingCount,places.types,places.photos"
        ),
    )


class PlaceDetailsHeaders(PlacesAPIHeaders):
    field_mask: str = Field(serialization_alias="X-Goog-FieldMask")
