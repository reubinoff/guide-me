from functools import lru_cache

from pydantic import Field
from pydantic_extra_types.language_code import LanguageAlpha2
from pydantic_settings import BaseSettings, SettingsConfigDict

ENGLISH_LANGUAGE = LanguageAlpha2("en")


class DBSettings(BaseSettings):
    hostname: str = Field(..., description="Database hostname")
    password: str = Field(..., description="Database password")
    username: str = Field(..., description="Database username")
    name: str = Field(..., description="Database name")
    port: int = Field(5432, description="Database port")
    async_db: bool = Field(True, description="Use async database driver (asyncpg) instead of sync (psycopg2)")

    enforce_ssl_mode: bool = Field(True, description="Enforce SSL mode")
    echo_enabled: bool = Field(False, description="Enable echo")
    echo_pool_enabled: bool = Field(False, description="Enable echo pool")
    pool_size: int = Field(30, description="Database pool size")
    max_overflow: int = Field(100, description="Database max overflow")
    timeout: float = Field(60.0, description="Database timeout")
    pool_timeout: float = Field(30.0, description="Seconds to wait for a pool connection")

    model_config = SettingsConfigDict(
        env_prefix="DB_",
        frozen=True,
    )

    def build_db_url(self, async_db: bool) -> str:
        db_adapter = "postgresql+asyncpg" if async_db else "postgresql+psycopg2"
        url = f"{db_adapter}://{self.username}:{self.password}@{self.hostname}:{self.port}"
        if self.name:
            url += f"/{self.name}"
        return url


class AzureConfig(BaseSettings):
    openai_endpoint: str = Field(..., description="Azure OpenAI endpoint")
    openai_api_key: str = Field(..., description="Azure OpenAI API key")
    openai_api_version: str = "2024-12-01-preview"
    model_name: str = "gpt-5.3-chat"
    openai_max_tokens: int = Field(2000, gt=0)

    speech_region: str = Field("northeurope", description="Azure Speech region")
    speech_key: str = Field(..., description="Azure Speech key")
    speech_endpoint: str = Field(..., description="Azure Speech endpoint")

    model_config = SettingsConfigDict(
        env_prefix="AZURE_",
    )


class GoogleMapsConfig(BaseSettings):
    maps_api_key: str = Field(..., description="Google Maps API key")

    min_user_ratings_total: int = Field(10, gt=0)
    min_rating: float = Field(2.5, ge=0, le=5)
    radius_in_meters: int = 60
    max_results_per_location: int = 10
    default_language: LanguageAlpha2 = Field(ENGLISH_LANGUAGE, description="Default language for results")

    default_place_types: list[str] = Field(
        default=["tourist_attraction", "historical_landmark", "museum", "art_gallery", "park", "amphitheatre"],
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

    model_config = SettingsConfigDict(
        env_prefix="GOOGLE_",
    )


class OAuthConfig(BaseSettings):
    google_client_id: str = Field(..., description="Google OAuth2 Client ID")
    google_client_secret: str = Field(..., description="Google OAuth2 Client Secret")
    google_redirect_uri: str = "http://localhost:8000/auth/google/cb"
    frontend_redirect_url: str = "http://localhost:5173/callback"

    model_config = SettingsConfigDict(
        env_prefix="OAUTH_",
    )


class JWTConfig(BaseSettings):
    secret_key: str = Field(..., description="JWT Secret Key for signing tokens")
    algorithm: str = Field("HS256", description="JWT Algorithm")
    # Legacy field - kept for backwards compatibility, use access_token_expiration_minutes
    expiration_minutes: int = Field(1440, description="JWT Token expiration in minutes (default 24 hours)")
    # New refresh token settings
    access_token_expiration_minutes: int = Field(60, description="Access token expiration in minutes (default 1 hour)")
    refresh_token_expiration_days: int = Field(90, description="Refresh token expiration in days (default 90 days)")
    refresh_token_length: int = Field(64, description="Refresh token length in bytes (URL-safe random)")
    # Grace period for token rotation - allows old token to be reused if client didn't receive new token
    # This handles edge cases like page reload during token refresh (e.g., PWA service worker updates)
    rotation_grace_period_seconds: int = Field(
        30, description="Grace period in seconds after token rotation during which old token is still valid"
    )
    # Bcrypt rounds for refresh token hashing (12 for production, 4 for tests)
    bcrypt_rounds: int = Field(12, ge=4, le=31, description="Bcrypt cost factor for refresh token hashing")

    model_config = SettingsConfigDict(
        env_prefix="JWT_",
    )


class RateLimitConfig(BaseSettings):
    refresh_endpoint_limit: int = Field(10, description="Max requests per window for refresh endpoint")
    refresh_endpoint_window: int = Field(60, description="Window size in seconds")
    enabled: bool = Field(True, description="Enable/disable rate limiting")
    # Trusted proxy IPs/CIDRs - only trust X-Forwarded-For from these sources
    # Common values: 127.0.0.1 (localhost), 10.0.0.0/8 (private), 172.16.0.0/12 (private), 192.168.0.0/16 (private)
    # For cloud providers: add their load balancer IP ranges
    trusted_proxies: list[str] = Field(
        default=["127.0.0.1", "::1"],
        description="List of trusted proxy IPs or CIDR ranges that can set X-Forwarded-For",
    )

    model_config = SettingsConfigDict(
        env_prefix="RATE_LIMIT_",
    )


class CORSConfig(BaseSettings):
    allowed_origins: list[str] = Field(
        default=["http://localhost:5173"], description="List of allowed origins for CORS"
    )
    allow_credentials: bool = Field(True, description="Allow credentials in CORS requests")
    allow_methods: list[str] = Field(default=["*"], description="Allowed HTTP methods")
    allow_headers: list[str] = Field(default=["*"], description="Allowed HTTP headers")

    model_config = SettingsConfigDict(
        env_prefix="CORS_",
    )


class OverpassConfig(BaseSettings):
    endpoint: str = Field(
        default="https://overpass-api.de/api/interpreter",
        description="Overpass API endpoint",
    )
    timeout: int = Field(30, description="Request timeout in seconds")
    enabled: bool = Field(True, description="Enable Overpass API integration")
    max_results: int = Field(20, description="Maximum results to fetch")
    duplicate_distance_meters: float = Field(
        50.0,
        description="Distance threshold in meters to consider places as duplicates",
    )

    # Wikimedia cache settings
    wikimedia_cache_size: int = Field(
        1000,
        description="Maximum number of items to cache for Wikimedia API responses",
    )
    wikimedia_cache_ttl_days: int = Field(
        7,
        description="Cache TTL in days for Wikimedia content (images and Wikipedia data)",
    )

    # OSM types to query - mapped to tourist/historic places
    included_types: list[str] = Field(
        default=[
            "tourism=attraction",
            "tourism=museum",
            "tourism=artwork",
            "tourism=viewpoint",
            "historic=*",
            "amenity=place_of_worship",
            "amenity=fountain",
            "amenity=townhall",
            "amenity=theatre",
            "leisure=park",
            "leisure=garden",
        ],
        description="OSM tag queries for POI types",
    )

    model_config = SettingsConfigDict(
        env_prefix="OVERPASS_",
    )


class ServiceConfig(BaseSettings):
    # cloud
    google_maps: GoogleMapsConfig = Field(default_factory=GoogleMapsConfig, description="Google Maps configuration")
    overpass: OverpassConfig = Field(default_factory=OverpassConfig, description="Overpass API configuration")
    azure: AzureConfig = Field(default_factory=AzureConfig, description="Azure OpenAI configuration")

    # authentication
    oauth: OAuthConfig = Field(default_factory=OAuthConfig, description="OAuth configuration")
    jwt: JWTConfig = Field(default_factory=JWTConfig, description="JWT configuration")

    # CORS
    cors: CORSConfig = Field(default_factory=CORSConfig, description="CORS configuration")

    # Rate limiting
    rate_limit: RateLimitConfig = Field(default_factory=RateLimitConfig, description="Rate limiting configuration")

    logfire_token: str | None = Field(None, description="Logfire token for logging")
    use_logfire: bool = Field(False, description="Use Logfire for logging")
    log_level: str = Field("INFO", description="Logging level")
    service_name: str = Field("guide-me", description="Service name for logging")
    environment: str = Field("development", description="Environment")

    db: DBSettings = Field(default_factory=DBSettings, description="Database configuration")

    model_config = SettingsConfigDict(
        env_file=["dev.env"],
        env_file_encoding="utf-8",
        frozen=True,
    )


@lru_cache
def get_config() -> ServiceConfig:
    return ServiceConfig()
