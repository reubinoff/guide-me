from typing import Literal

from pydantic import BaseModel, Field
from pydantic_extra_types.language_code import LanguageAlpha2

from service.models.location import Coordinates
from service.utils import language_alpha2_to_google_code


class CircleLocation(BaseModel):
    center: dict[str, float]
    radius: float


class LocationRestriction(BaseModel):
    circle: CircleLocation


class SearchNearbyRequest(BaseModel):
    included_types: list[str] = Field(serialization_alias="includedTypes")
    excluded_types: list[str] = Field(serialization_alias="excludedTypes")
    max_result_count: int = Field(serialization_alias="maxResultCount", ge=1, le=20)
    location_restriction: LocationRestriction = Field(serialization_alias="locationRestriction")
    rank_preference: Literal["DISTANCE", "POPULARITY"] = Field(serialization_alias="rankPreference", default="DISTANCE")
    language_code: str | None = Field(serialization_alias="languageCode", default=None)

    @classmethod
    def from_coordinates(
        cls,
        coordinates: Coordinates,
        radius: int,
        included_types: list[str],
        excluded_types: set[str],
        max_results: int = 20,
        language_code: str | None = None,
    ) -> "SearchNearbyRequest":
        lang_google_code = language_alpha2_to_google_code(LanguageAlpha2(language_code)) if language_code else None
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
            language_code=lang_google_code,
        )


class PlacesAPIHeaders(BaseModel):
    content_type: str = Field(serialization_alias="Content-Type", default="application/json")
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
