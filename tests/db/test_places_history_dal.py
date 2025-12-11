import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db import PlacesTable
from service.db.places_history_dal import PlacesHistoryDAL, PlacesHistoryResult
from service.db.tables.users import UsersTable
from service.db.users_dal import UsersDAL
from service.models.auth import GoogleUserInfo
from service.utils.init_db import get_async_session


@pytest.fixture
async def places_history_dal(db_session: AsyncSession) -> PlacesHistoryDAL:
    return PlacesHistoryDAL(db_session)


@pytest.fixture
async def users_dal(db_session: AsyncSession) -> UsersDAL:
    return UsersDAL(db_session)


@pytest.fixture
async def sample_user(users_dal: UsersDAL) -> UsersTable:
    unique_id = str(uuid.uuid4())[:8]
    user_info = GoogleUserInfo(
        email=f"testuser-{unique_id}@example.com",
        name=f"Test User {unique_id}",
        google_id=f"google{unique_id}",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )
    return await users_dal.add_user(user_info)


class TestPlacesHistoryDALAddNewPlace:
    """Tests for adding place visit records."""

    async def test_add_place_with_valid_user_id(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        place_for_test = places[0]
        await places_history_dal.add_new_place(sample_user.id, place_for_test.id)

        places_result = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )
        assert len(places_result) == 1
        assert places_result[0].places_history.id == place_for_test.id

    async def test_add_multiple_visits_same_place(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)
        await places_history_dal.add_new_place(sample_user.id, places[1].id)

        new_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )
        assert len(new_places) == 2
        assert all(p.places_history.id in {pl.id for pl in places} for p in new_places)

    async def test_add_different_places_same_user(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)
        await places_history_dal.add_new_place(sample_user.id, places[1].id)

        # Verify both places are recorded
        new_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )
        assert len(new_places) == 2
        assert all(p.places_history.id in {pl.id for pl in places} for p in new_places)

    async def test_add_place_commits_to_database(
        self,
        db_session: AsyncSession,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        places_history_dal = PlacesHistoryDAL(db_session)
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        # Create a new session to verify the commit happened
        config = get_config()
        async with get_async_session(config.db) as new_session:
            new_dal = PlacesHistoryDAL(new_session)
            new_places = await new_dal.get_places_by_user(
                sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
            )

            assert len(new_places) == 1
            assert new_places[0].places_history.id == places[0].id


class TestPlacesHistoryDALGetUsersByPlaceId:
    """Tests for getting users who visited a place."""

    async def test_get_users_for_existing_place(
        self, places_history_dal: PlacesHistoryDAL, sample_user: UsersTable, places: list[PlacesTable]
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        fetched_users = await places_history_dal.get_users_by_google_place_id(places[0].google_place_id, count=10)

        assert len(fetched_users) == 1
        assert isinstance(fetched_users[0], UsersTable)
        assert fetched_users[0].email == sample_user.email

    async def test_get_users_with_count_limit(
        self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL, places: list[PlacesTable]
    ):
        for i in range(5):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            user = await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user.id, places[0].id)

        # Get only 3 users
        users = await places_history_dal.get_users_by_google_place_id(places[0].google_place_id, count=3)

        assert len(users) == 3

    async def test_get_users_ordering_most_recent_first(
        self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL, places: list[PlacesTable]
    ):
        user_emails = []
        for i in range(3):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            user = await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user.id, places[0].id)
            user_emails.append(user_info.email)

        users = await places_history_dal.get_users_by_google_place_id(places[0].google_place_id, count=10)

        # Most recent should be first (last added)
        assert users[0].email == user_emails[2]
        assert users[1].email == user_emails[1]
        assert users[2].email == user_emails[0]

    async def test_multiple_users_same_place(
        self, places_history_dal: PlacesHistoryDAL, users_dal: UsersDAL, places: list[PlacesTable]
    ):
        # Create multiple users
        user_infos: list[GoogleUserInfo] = []
        for i in range(3):
            user_info = GoogleUserInfo(
                email=f"user{i}@example.com",
                name=f"User {i}",
                google_id=f"google{i}",
                picture=f"https://example.com/photo{i}.jpg",
                email_verified=True,
            )
            user = await users_dal.add_user(user_info)
            await places_history_dal.add_new_place(user.id, places[0].id)
            user_infos.append(user_info)

        users = await places_history_dal.get_users_by_google_place_id(places[0].google_place_id, count=10)

        assert len(users) == 3
        user_emails = {u.email for u in users}
        assert user_emails == {ui.email for ui in user_infos}


class TestPlacesHistoryDALGetPlacesByUser:
    async def test_get_places_for_existing_user(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )

        assert len(fetched_places) == 1
        assert isinstance(fetched_places[0], PlacesHistoryResult)
        assert fetched_places[0].places_history.id == places[0].id

    async def test_get_places_filter_by_since(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        # Query with since in the future - should return no results
        future = datetime.now(UTC) + timedelta(hours=1)
        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, future, count=10, language=language_en
        )
        assert len(fetched_places) == 0

        # Query with since in the past - should return results
        past = datetime.now(UTC) - timedelta(hours=1)
        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, past, count=10, language=language_en
        )
        assert len(fetched_places) == 1

    async def test_get_places_count_limit(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        for p in places:
            await places_history_dal.add_new_place(sample_user.id, p.id)

        # Get only 3 places
        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=3, language=language_en
        )

        assert len(fetched_places) == 3

    async def test_get_places_ordering_most_recent_first(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        for p in places:
            await places_history_dal.add_new_place(sample_user.id, p.id)

        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )

        # Most recent should be first (last added)
        assert fetched_places[0].places_history.id == places[-1].id
        assert fetched_places[1].places_history.id == places[-2].id
        assert fetched_places[2].places_history.id == places[-3].id

    async def test_get_places_nonexistent_user(self, places_history_dal: PlacesHistoryDAL, language_en: LanguageAlpha2):
        places_result = await places_history_dal.get_places_by_user(
            999999, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )

        assert places_result == []

    async def test_get_places_no_matches_since_filter(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        # Query with since far in the future
        far_future = datetime.now(UTC) + timedelta(days=30)
        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, far_future, count=10, language=language_en
        )

        assert fetched_places == []

    async def test_get_places_with_translation(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        """Test that translation is included in results."""
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )

        assert len(fetched_places) == 1
        # Translation should be present (places fixture creates with language_en)
        assert fetched_places[0].translation is not None
        assert fetched_places[0].translation.language == language_en

    async def test_get_places_deduplicates_same_place(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_en: LanguageAlpha2,
    ):
        """Test that visiting the same place multiple times returns only one result."""
        # Add the same place 3 times
        await places_history_dal.add_new_place(sample_user.id, places[0].id)
        await places_history_dal.add_new_place(sample_user.id, places[0].id)
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id, datetime.now(UTC) - timedelta(hours=1), count=10, language=language_en
        )

        # Should return only 1 unique place despite 3 history entries
        assert len(fetched_places) == 1
        assert fetched_places[0].place.id == places[0].id

    async def test_get_places_fallback_to_any_available_translation(
        self,
        places_history_dal: PlacesHistoryDAL,
        sample_user: UsersTable,
        places: list[PlacesTable],
        language_he: LanguageAlpha2,
        language_en: LanguageAlpha2,
    ):
        """Test that translation falls back to any available language when preferred and default not found."""
        # places fixture creates places with English translation only
        await places_history_dal.add_new_place(sample_user.id, places[0].id)

        # Request Hebrew (which doesn't exist), with Hebrew as fallback too
        # Should fall back to English (the only available translation)
        fetched_places = await places_history_dal.get_places_by_user(
            sample_user.id,
            datetime.now(UTC) - timedelta(hours=1),
            count=10,
            language=language_he,
            fallback_language=language_he,  # Fallback is also Hebrew
        )

        assert len(fetched_places) == 1
        # Should still return with a translation (English) since that's available
        assert fetched_places[0].translation is not None
        assert fetched_places[0].translation.language == language_en
