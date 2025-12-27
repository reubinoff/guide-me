"""
Test fixtures for database setup, test data, and common objects.

This module contains all pytest fixtures used across tests.
"""

import json
import random
import uuid
from pathlib import Path

import pytest
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db import PlacesHistoryTable, UsersTable
from service.db.places_dal import PlacesDAL
from service.db.service_dal import ServiceDAL
from service.db.tables import PlacesTable
from service.db.tables.place_translations import PlaceTranslationsTable
from service.logic import GoogleMapsService
from service.logic.genai.models import PlaceDetailsAiResponse
from service.models.location import Coordinates, PlaceDetails, PlaceProvider

# Test data directory
RESOURCES_DIR = Path(__file__).parent / "resources"


# Database Session Fixtures


@pytest.fixture
async def db_session() -> AsyncSession:
    """Create a database session for testing."""
    from service.config import get_config
    from service.utils.init_db import get_async_session

    config = get_config()
    async with get_async_session(config.db) as session:
        yield session
        await session.rollback()  # Rollback any changes after the test


@pytest.fixture
async def async_service_dal(db_session: AsyncSession) -> ServiceDAL:
    """Create ServiceDAL instance with test database session."""
    return ServiceDAL(db_session)


@pytest.fixture
async def places_dal(db_session: AsyncSession) -> PlacesDAL:
    """Create PlacesDAL instance with test database session."""
    return PlacesDAL(db_session)


# Test Data Fixtures


@pytest.fixture
def places_result_data() -> dict:
    """Load mock Google Places API search results."""
    with open(RESOURCES_DIR / "places_result.json", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def address_result_data() -> dict:
    """Load mock Google Maps Geocoding API results."""
    with open(RESOURCES_DIR / "address_result.json", encoding="utf-8") as f:
        return json.load(f)


# Coordinate Fixtures


@pytest.fixture
def test_coordinates() -> Coordinates:
    """Test coordinates (Vienna, Austria)."""
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def vienna_coordinates() -> Coordinates:
    """Vienna coordinates (same as test_coordinates, kept for backward compatibility)."""
    return Coordinates(latitude=48.208493, longitude=16.373077)


# Language Fixtures


@pytest.fixture
def language_en() -> LanguageAlpha2:
    """English language fixture."""
    return LanguageAlpha2("en")


@pytest.fixture
def language_he() -> LanguageAlpha2:
    """Hebrew language fixture."""
    return LanguageAlpha2("he")


# Service Fixtures


@pytest.fixture
def google_maps_service(mock_aiohttp):
    """Create GoogleMapsService with mocked HTTP responses."""
    return GoogleMapsService()


# Database Entity Fixtures


@pytest.fixture
async def places(async_service_dal: ServiceDAL, language_en: LanguageAlpha2) -> list[PlacesTable]:
    """Create multiple test places in the database."""
    places_items: list[PlacesTable] = []
    for i in range(random.randint(3, 10)):
        place = PlaceDetails(
            place_id=f"place_{i}",
            provider=PlaceProvider.GOOGLE,
            name=f"Place {i}",
            address=f"Address {i}",
            coordinates=Coordinates(
                latitude=random.uniform(48.208493, 48.208493), longitude=random.uniform(16.373077, 16.373077)
            ),
            category="restaurant",
            rating=random.uniform(1, 5),
            user_ratings_total=random.randint(0, 1000),
            distance_meters=random.uniform(0, 1000),
            vicinity=f"Vicinity {i}",
            types=["restaurant", "bar", "cafe"],
            thumbnail_url=f"https://example.com/thumbnail_{i}.jpg",
        )
        place_db, _ = await async_service_dal.places_dal.add_new_place(place, language_en)
        places_items.append(place_db)
    return places_items


@pytest.fixture
async def users(async_service_dal: ServiceDAL) -> list[UsersTable]:
    """Create multiple test users in the database."""
    users_items: list[UsersTable] = []
    for i in range(random.randint(3, 10)):
        user = UsersTable(
            email=f"user_{i}@example.com",
            name=f"User {i}",
            picture=f"https://example.com/picture_{i}.jpg",
            google_id=f"google_{i}",
        )
        users_items.append(await async_service_dal.users_dal.add_user(user))
    return users_items


@pytest.fixture
async def user_history(
    async_service_dal: ServiceDAL, users: list[UsersTable], places: list[PlacesTable]
) -> list[PlacesHistoryTable]:
    """Create test user history entries linking users to places."""
    user_history_items: list[PlacesHistoryTable] = []
    for u in users:
        for i in range(random.randint(0, len(places))):
            p = places[i]
            user_history_items.append(await async_service_dal.places_history_dal.add_new_place(u.id, p.id))
    return user_history_items


# GenAI Fixtures


@pytest.fixture
def sample_ai_response() -> PlaceDetailsAiResponse:
    """Create sample AI response for testing GenAI functionality."""
    summary_text = (
        "St. Stephen's Cathedral is a stunning Gothic masterpiece and Vienna's most important religious building."
    )
    return PlaceDetailsAiResponse(
        summary=summary_text,
        highlights=[
            "Iconic Gothic architecture with colorful tile roof",
            "Climb the South Tower for panoramic city views",
            "Explore the catacombs beneath the cathedral",
            "Marvel at the intricate stone carvings and stained glass",
        ],
    )


@pytest.fixture
def sample_place() -> PlacesTable:
    """Create sample place for testing (without name/address - use translation)."""
    return PlacesTable(
        id=1,
        provider_id="ChIJ9wQBJOQHbUcRoW8D2tDapRw",
        provider="google",
        latitude=48.208493,
        longitude=16.373077,
        thumbnail_url="https://example.com/stephansdom.jpg",
    )


@pytest.fixture
def sample_translation(sample_place: PlacesTable) -> PlaceTranslationsTable:
    """Create sample translation for testing."""
    return PlaceTranslationsTable(
        id=1,
        place_id=sample_place.id,
        language=LanguageAlpha2("en"),
        name="Stephansdom",
        address="Stephansplatz 3, 1010 Vienna, Austria",
    )


@pytest.fixture
def sample_place_details() -> PlaceDetails:
    """Create sample PlaceDetails for testing with unique identifiers."""
    unique_id = str(uuid.uuid4())[:8]
    return PlaceDetails(
        place_id=f"google_place_{unique_id}",
        provider=PlaceProvider.GOOGLE.value,
        name=f"Test Place {unique_id}",
        address=f"123 Test St, Test City {unique_id}",
        coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
        category="restaurant",
        rating=4.5,
        user_ratings_total=100,
        distance_meters=500.0,
        vicinity="Test Vicinity",
        types=["restaurant", "food"],
        thumbnail_url="https://example.com/thumbnail.jpg",
    )


@pytest.fixture
def sample_place_details_en() -> PlaceDetails:
    """Sample place details in English."""
    return PlaceDetails(
        place_id="ChIJ_test_place_123",
        provider=PlaceProvider.GOOGLE.value,
        name="Test Restaurant",
        address="123 Test Street, Vienna, Austria",
        coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
        category="restaurant",
        rating=4.5,
        user_ratings_total=100,
        distance_meters=500.0,
        thumbnail_url="https://example.com/thumb.jpg",
    )


@pytest.fixture
def sample_place_details_he() -> PlaceDetails:
    """Same place details in Hebrew."""
    return PlaceDetails(
        place_id="ChIJ_test_place_123",  # Same place ID
        provider=PlaceProvider.GOOGLE.value,
        name="מסעדת בדיקה",
        address="רחוב בדיקה 123, וינה, אוסטריה",
        coordinates=Coordinates(latitude=48.208493, longitude=16.373077),
        category="restaurant",
        rating=4.5,
        user_ratings_total=100,
        distance_meters=500.0,
        thumbnail_url="https://example.com/thumb.jpg",
    )
