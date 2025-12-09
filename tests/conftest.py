import json
import random
from pathlib import Path
from unittest.mock import MagicMock

import logfire
import pytest
from aioresponses import aioresponses
from dotenv import load_dotenv
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db import PlacesHistoryTable, UsersTable
from service.utils.init_db import drop_tables, get_async_session

TEST_ENV_FILE = Path(__file__).parent / "test.env"
if TEST_ENV_FILE.exists():
    load_dotenv(TEST_ENV_FILE)

from service.config import get_config
from service.db.service_dal import ServiceDAL
from service.db.tables import PlacesTable
from service.logic import GoogleMapsService  # noqa: E402
from service.logic.genai.models import PlaceDetailsAiResponse  # noqa: E402
from service.models.location import Coordinates, PlaceDetails  # noqa: E402
from service.utils.init_db import init_tables

# Test data directory
RESOURCES_DIR = Path(__file__).parent / "resources"


logfire.configure(send_to_logfire=False, service_name="tests")


@pytest.fixture(scope="function", autouse=True)
def init_test_database():
    """Initialize database tables before running tests."""
    config = get_config()
    drop_tables(config.db)
    init_tables(config.db)
    yield


@pytest.fixture
def places_result_data() -> dict:
    with open(RESOURCES_DIR / "places_result.json") as f:
        return json.load(f)


@pytest.fixture
def address_result_data() -> dict:
    with open(RESOURCES_DIR / "address_result.json") as f:
        return json.load(f)


@pytest.fixture
async def db_session() -> AsyncSession:
    """Create a database session for testing."""
    config = get_config()
    async with get_async_session(config.db) as session:
        yield session
        await session.rollback()  # Rollback any changes after the test


@pytest.fixture
async def async_service_dal(db_session: AsyncSession) -> ServiceDAL:
    return ServiceDAL(db_session)


@pytest.fixture
async def places(async_service_dal: ServiceDAL) -> list[PlacesTable]:
    places_items: list[PlacesTable] = []
    for i in range(random.randint(3, 10)):
        place = PlaceDetails(
            place_id=f"place_{i}",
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
        places_items.append(await async_service_dal.places_dal.add_new_place(place))
    return places_items


@pytest.fixture
async def users(async_service_dal: ServiceDAL) -> list[UsersTable]:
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
    user_history_items: list[PlacesHistoryTable] = []
    for u in users:
        for i in range(random.randint(0, len(places))):
            p = places[i]
            user_history_items.append(await async_service_dal.places_history_dal.add_new_place(u.email, p.id))
    return user_history_items


@pytest.fixture
def mock_aiohttp(places_result_data: dict, address_result_data: dict):
    import re

    with aioresponses() as m:
        # Mock the Places API searchNearby endpoint
        m.post(
            "https://places.googleapis.com/v1/places:searchNearby",
            payload=places_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Geocoding API reverse geocoding endpoint
        # Use regex pattern to match URL with any query parameters
        m.get(
            re.compile(r"https://maps\.googleapis\.com/maps/api/geocode/json\?.*"),
            payload=address_result_data,
            status=200,
            repeat=True,
        )

        # Mock the Places API get place details endpoint
        # Using regex pattern to match any place ID
        m.get(
            re.compile(r"https://places\.googleapis\.com/v1/places/[^/]+$"),
            payload={
                "id": "ChIJ9wQBJOQHbUcRoW8D2tDapRw",
                "displayName": {"text": "Stephansdom"},
                "photos": [],
            },
            status=200,
            repeat=True,
        )

        yield m


@pytest.fixture
def test_coordinates() -> Coordinates:
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def vienna_coordinates() -> Coordinates:
    return Coordinates(latitude=48.208493, longitude=16.373077)


@pytest.fixture
def google_maps_service(mock_aiohttp):
    return GoogleMapsService()


# GenAI Agent Fixtures


@pytest.fixture
def sample_ai_response() -> PlaceDetailsAiResponse:
    """Create sample AI response for testing."""
    return PlaceDetailsAiResponse(
        summary="St. Stephen's Cathedral is a stunning Gothic masterpiece and Vienna's most important religious building.",
        highlights=[
            "Iconic Gothic architecture with colorful tile roof",
            "Climb the South Tower for panoramic city views",
            "Explore the catacombs beneath the cathedral",
            "Marvel at the intricate stone carvings and stained glass",
        ],
        guide="",
        guide_duration_minutes=45,
    )


@pytest.fixture
def mock_agent_result(sample_ai_response: PlaceDetailsAiResponse) -> MagicMock:
    """Create mock agent result with sample AI response."""
    mock_result = MagicMock()
    mock_result.output = sample_ai_response
    return mock_result
