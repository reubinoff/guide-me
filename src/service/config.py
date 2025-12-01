from functools import cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceConfig(BaseSettings):
    radius_in_meters: int = 60
    max_results_per_location: int = 10
    min_user_ratings_total: int = 10
    min_rating: float = 2.5

    google_maps_api_key: str = Field(..., description="Google Maps API key")

    default_place_types: list[str] = Field(
        default=[
            "tourist_attraction",
            "historical_landmark",
            "museum",
            "art_gallery",
            "park",
        ],
        description="Places worth visiting during a tour - each type makes 1 API call",
    )
    excluded_place_types: list[str] = Field(
        default=[
            "gas_station",
            "parking",
            "car_repair",
            "car_wash",
            "car_dealer",
            "atm",
            "bank",
            "lawyer",
            "doctor",
            "hospital",
            "pharmacy",
            "dentist",
            "physiotherapist",
            "veterinary_care",
            "postal_code",
            "real_estate_agency",
            "insurance_agency",
            "accounting",
            "restaurant",
            "cafe",
            "bar",
            "night_club",
            "meal_takeaway",
            "meal_delivery",
            "store",
            "shopping_mall",
            "supermarket",
            "convenience_store",
            "clothing_store",
            "shoe_store",
            "jewelry_store",
            "book_store",
            "electronics_store",
            "lodging",
            "moving_company",
            "travel_agency",
            "storage",
            "laundry",
            "hair_care",
            "beauty_salon",
            "spa",
            "school",
            "primary_school",
            "secondary_school",
        ],
        description="Exclude services and amenities - focus only on tour destinations (max 50 types for new API)",
    )

    logfire_token: str | None = Field(None, description="Logfire token for logging")
    log_level: str = Field("INFO", description="Logging level")
    service_name: str = Field("guide-me", description="Service name for logging")
    environment: str = Field("development", description="Environment")

    azure_openai_endpoint: str = Field(..., description="Azure OpenAI endpoint base URL")
    azure_openai_api_key: str = Field(..., description="Azure OpenAI API key")
    azure_openai_api_version: str = Field(
        "2024-05-01-preview",
        description="Azure OpenAI API version",
    )
    azure_openai_deployment: str = Field(..., description="Azure OpenAI chat deployment name")
    azure_openai_temperature: float = Field(
        1,
        ge=0.0,
        le=2.0,
        description="Default temperature for Azure OpenAI calls",
    )
    azure_openai_max_tokens: int = Field(
        800,
        gt=0,
        description="Upper bound for tokens used when calling Azure OpenAI",
    )

    model_config = SettingsConfigDict(
        env_file=["dev.env"],
        env_file_encoding="utf-8",
    )


@cache
def get_config() -> ServiceConfig:
    return ServiceConfig()
