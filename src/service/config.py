# flake8: noqa: E501
from functools import cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceConfig(BaseSettings):
    radius_in_meters: int = 50
    max_results_per_location: int = 10

    google_maps_api_key: str = Field(..., description="Google Maps API key")

    default_place_types: list[str] = Field(
        default=[
            "tourist_attraction",
            "museum",
            "park",
            "landmark",
            "art_gallery",
            "point_of_interest",
        ],
    )

    excluded_place_types: list[str] = Field(
        default=["gas_station", "parking", "car_repair", "car_wash", "car_dealer", "atm", "lawyer"],
        description="Place types to exclude from results",
    )

    logfire_token: str | None = Field(None, description="Logfire token for logging")
    log_level: str = Field("INFO", description="Logging level")
    service_name: str = Field("guide-me", description="Service name for logging")

    model_config = SettingsConfigDict(
        env_file=["dev.env"],
        env_file_encoding="utf-8",
    )


@cache
def get_config() -> ServiceConfig:
    return ServiceConfig()
