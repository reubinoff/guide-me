import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.places_history_dal import PlacesHistoryDAL
from service.db.tables.places_history import PlacesHistoryTable
from service.db.tables.users import UsersTable
from service.db.users_dal import UsersDAL
from service.models.auth import GoogleUserInfo
from service.models.exceptions import UserNotFoundError
from service.utils.init_db import get_async_session


@pytest.fixture
async def db_session() -> AsyncSession:
    """Create a database session for testing."""
    config = get_config()
    async with get_async_session(config.db) as session:
        yield session
        await session.rollback()  # Rollback any changes after the test


@pytest.fixture
async def places_history_dal(db_session: AsyncSession) -> PlacesHistoryDAL:
    """Create PlacesHistoryDAL instance for testing."""
    return PlacesHistoryDAL(db_session)


@pytest.fixture
async def users_dal(db_session: AsyncSession) -> UsersDAL:
    """Create UsersDAL instance for testing."""
    return UsersDAL(db_session)


@pytest.fixture
async def sample_user(users_dal: UsersDAL) -> GoogleUserInfo:
    """Create and return a sample user in the database."""

    unique_id = str(uuid.uuid4())[:8]
    user_info = GoogleUserInfo(
        email=f"testuser-{unique_id}@example.com",
        name=f"Test User {unique_id}",
        google_id=f"google{unique_id}",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )
    await users_dal.add_user(user_info)
    return user_info


class TestPlacesHistoryDALAddNewPlace:
    """Tests for adding place visit records."""

    async def test_add_place_with_valid_email(self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo):
        """Test adding a place visit with a valid user email."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        await places_history_dal.add_new_place(sample_user.email, place_id)

        # Verify the place was added
        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
        )
        assert len(places) == 1
        assert places[0].google_place_id == place_id

    async def test_add_multiple_visits_same_place(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test that multiple visits to the same place are allowed."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        # Add same place twice
        await places_history_dal.add_new_place(sample_user.email, place_id)
        await places_history_dal.add_new_place(sample_user.email, place_id)

        # Verify both visits are recorded
        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
        )
        assert len(places) == 2
        assert all(p.google_place_id == place_id for p in places)

    async def test_add_different_places_same_user(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test adding different places for the same user."""
        place_id_1 = "ChIJN1t_tDeuEmsRUsoyG83frY4"
        place_id_2 = "ChIJP5iLHkJwhlQRkxL5GK2-_VY"

        await places_history_dal.add_new_place(sample_user.email, place_id_1)
        await places_history_dal.add_new_place(sample_user.email, place_id_2)

        # Verify both places are recorded
        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
        )
        assert len(places) == 2
        place_ids = {p.google_place_id for p in places}
        assert place_ids == {place_id_1, place_id_2}

    async def test_add_place_nonexistent_user(self, places_history_dal: PlacesHistoryDAL):
        """Test that adding a place for a non-existent user raises an exception."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"
        with pytest.raises(UserNotFoundError) as exc_info:
            await places_history_dal.add_new_place("nonexistent@example.com", place_id)

        assert "not found" in str(exc_info.value).lower()

    async def test_add_place_commits_to_database(self, db_session: AsyncSession, sample_user: GoogleUserInfo):
        """Test that add_new_place commits changes to the database."""

        places_history_dal = PlacesHistoryDAL(db_session)
        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        await places_history_dal.add_new_place(sample_user.email, place_id)

        # Create a new session to verify the commit happened
        config = get_config()
        async with get_async_session(config.db) as new_session:
            new_dal = PlacesHistoryDAL(new_session)
            places = await new_dal.get_places_by_user(
                sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
            )

            assert len(places) == 1
            assert places[0].google_place_id == place_id


class TestPlacesHistoryDALGetUsersByPlaceId:
    """Tests for getting users who visited a place."""

    async def test_get_users_for_existing_place(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test getting users for a place that has been visited."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"
        await places_history_dal.add_new_place(sample_user.email, place_id)

        users = await places_history_dal.get_users_by_google_place_id(place_id, count=10)

        assert len(users) == 1
        assert isinstance(users[0], UsersTable)
        assert users[0].email == sample_user.email

    async def test_get_users_with_count_limit(self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL):
        """Test that count limit is respected."""

        # Create multiple users
        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        for i in range(5):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user_info.email, place_id)

        # Get only 3 users
        users = await places_history_dal.get_users_by_google_place_id(place_id, count=3)

        assert len(users) == 3

    async def test_get_users_ordering_most_recent_first(
        self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL
    ):
        """Test that users are ordered by most recent visit first."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        # Create users with different visit times
        user_emails = []
        for i in range(3):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user_info.email, place_id)
            user_emails.append(user_info.email)

        users = await places_history_dal.get_users_by_google_place_id(place_id, count=10)

        # Most recent should be first (last added)
        assert users[0].email == user_emails[2]
        assert users[1].email == user_emails[1]
        assert users[2].email == user_emails[0]

    async def test_get_users_nonexistent_place(self, places_history_dal: PlacesHistoryDAL):
        """Test getting users for a place that hasn't been visited returns empty list."""
        users = await places_history_dal.get_users_by_google_place_id("ChIJNonexistent", count=10)

        assert users == []

    async def test_multiple_users_same_place(self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL):
        """Test multiple different users visiting the same place."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"

        # Create multiple users
        user_infos = []
        for i in range(3):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user_info.email, place_id)
            user_infos.append(user_info)

        users = await places_history_dal.get_users_by_google_place_id(place_id, count=10)

        assert len(users) == 3
        user_emails = {u.email for u in users}
        assert user_emails == {ui.email for ui in user_infos}


class TestPlacesHistoryDALGetPlacesByUser:
    """Tests for getting place visit history for a user."""

    async def test_get_places_for_existing_user(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test getting places for a user who has visited places."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"
        await places_history_dal.add_new_place(sample_user.email, place_id)

        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
        )

        assert len(places) == 1
        assert isinstance(places[0], PlacesHistoryTable)
        assert places[0].google_place_id == place_id

    async def test_get_places_filter_by_since(self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo):
        """Test filtering places by since datetime."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"
        await places_history_dal.add_new_place(sample_user.email, place_id)

        # Query with since in the future - should return no results
        future = datetime.now(UTC) + timedelta(hours=1)
        places = await places_history_dal.get_places_by_user(sample_user.email, future, count=10)
        assert len(places) == 0

        # Query with since in the past - should return results
        past = datetime.now(UTC) - timedelta(hours=1)
        places = await places_history_dal.get_places_by_user(sample_user.email, past, count=10)
        assert len(places) == 1

    async def test_get_places_count_limit(self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo):
        """Test that count limit is respected."""
        # Add multiple places
        for i in range(5):
            place_id = f"ChIJPlace{i}"
            await places_history_dal.add_new_place(sample_user.email, place_id)

        # Get only 3 places
        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=3
        )

        assert len(places) == 3

    async def test_get_places_ordering_most_recent_first(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test that places are ordered by most recent visit first."""
        place_ids = ["ChIJPlace1", "ChIJPlace2", "ChIJPlace3"]

        # Add places in order
        for place_id in place_ids:
            await places_history_dal.add_new_place(sample_user.email, place_id)

        places = await places_history_dal.get_places_by_user(
            sample_user.email, datetime.now(UTC) - timedelta(hours=1), count=10
        )

        # Most recent should be first (last added)
        assert places[0].google_place_id == place_ids[2]
        assert places[1].google_place_id == place_ids[1]
        assert places[2].google_place_id == place_ids[0]

    async def test_get_places_nonexistent_user(self, places_history_dal: PlacesHistoryDAL):
        """Test getting places for a non-existent user returns empty list."""
        places = await places_history_dal.get_places_by_user(
            "nonexistent@example.com", datetime.now(UTC) - timedelta(hours=1), count=10
        )

        assert places == []

    async def test_get_places_no_matches_since_filter(
        self, places_history_dal: PlacesHistoryDAL, sample_user: GoogleUserInfo
    ):
        """Test that empty list is returned when no places match since filter."""

        place_id = f"ChIJTest{uuid.uuid4().hex[:20]}"
        await places_history_dal.add_new_place(sample_user.email, place_id)

        # Query with since far in the future
        far_future = datetime.now(UTC) + timedelta(days=30)
        places = await places_history_dal.get_places_by_user(sample_user.email, far_future, count=10)

        assert places == []
