"""
Tests for UsersDAL - Database Access Layer for user operations.

Tests cover:
- Adding new users
- Updating existing users
- Getting users by email
- Handling edge cases
"""

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.tables.users import UsersTable
from service.db.users_dal import UsersDAL
from service.models.auth import GoogleUserInfo
from service.utils.init_db import get_async_session


@pytest.fixture
async def db_session() -> AsyncSession:
    """Create a database session for testing."""
    config = get_config()
    async with get_async_session(config.db) as session:
        yield session
        await session.rollback()  # Rollback any changes after the test


@pytest.fixture
async def users_dal(db_session: AsyncSession) -> UsersDAL:
    """Create UsersDAL instance for testing."""
    return UsersDAL(db_session)


@pytest.fixture
def sample_google_user_info() -> GoogleUserInfo:
    """Create sample Google user info for testing."""
    return GoogleUserInfo(
        email="testuser@example.com",
        name="Test User",
        google_id="google123456",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )


class TestUsersDALAddUser:
    """Tests for adding users to the database."""

    async def test_add_new_user(self, users_dal: UsersDAL, sample_google_user_info: GoogleUserInfo):
        """Test adding a new user to the database."""
        # Add the user
        await users_dal.add_user(sample_google_user_info)

        # Verify user was added
        user = await users_dal.get_user_by_email(sample_google_user_info.email)
        assert user is not None
        assert user.email == sample_google_user_info.email
        assert user.name == sample_google_user_info.name
        assert user.google_id == sample_google_user_info.google_id
        assert user.picture == sample_google_user_info.picture

    async def test_update_existing_user(self, users_dal: UsersDAL, sample_google_user_info: GoogleUserInfo):
        """Test updating an existing user in the database."""
        # Add the user first
        await users_dal.add_user(sample_google_user_info)

        # Create updated user info
        updated_user_info = GoogleUserInfo(
            email=sample_google_user_info.email,  # Same email
            name="Updated Test User",  # New name
            google_id=sample_google_user_info.google_id,
            picture="https://example.com/new-photo.jpg",  # New picture
            email_verified=True,
        )

        # Update the user
        await users_dal.add_user(updated_user_info)

        # Verify user was updated (not duplicated)
        user = await users_dal.get_user_by_email(sample_google_user_info.email)
        assert user is not None
        assert user.email == sample_google_user_info.email
        assert user.name == "Updated Test User"
        assert user.google_id == sample_google_user_info.google_id
        assert user.picture == "https://example.com/new-photo.jpg"

    async def test_add_multiple_users(self, users_dal: UsersDAL):
        """Test adding multiple different users."""
        user1 = GoogleUserInfo(
            email="user1@example.com",
            name="User One",
            google_id="google111",
            picture="https://example.com/photo1.jpg",
            email_verified=True,
        )
        user2 = GoogleUserInfo(
            email="user2@example.com",
            name="User Two",
            google_id="google222",
            picture="https://example.com/photo2.jpg",
            email_verified=True,
        )

        # Add both users
        await users_dal.add_user(user1)
        await users_dal.add_user(user2)

        # Verify both users exist
        retrieved_user1 = await users_dal.get_user_by_email(user1.email)
        retrieved_user2 = await users_dal.get_user_by_email(user2.email)

        assert retrieved_user1 is not None
        assert retrieved_user1.email == user1.email
        assert retrieved_user1.name == user1.name

        assert retrieved_user2 is not None
        assert retrieved_user2.email == user2.email
        assert retrieved_user2.name == user2.name

    async def test_update_user_preserves_google_id(self, users_dal: UsersDAL, sample_google_user_info: GoogleUserInfo):
        """Test that updating a user preserves the google_id."""
        # Add the user
        await users_dal.add_user(sample_google_user_info)

        # Get the user to check google_id
        original_user = await users_dal.get_user_by_email(sample_google_user_info.email)
        original_google_id = original_user.google_id

        # Update with same email but different info
        updated_info = GoogleUserInfo(
            email=sample_google_user_info.email,
            name="New Name",
            google_id=sample_google_user_info.google_id,
            picture="https://example.com/newphoto.jpg",
            email_verified=True,
        )
        await users_dal.add_user(updated_info)

        # Verify google_id is unchanged
        updated_user = await users_dal.get_user_by_email(sample_google_user_info.email)
        assert updated_user.google_id == original_google_id

    async def test_add_user_commits_to_database(
        self, db_session: AsyncSession, sample_google_user_info: GoogleUserInfo
    ):
        """Test that add_user commits changes to the database."""
        users_dal = UsersDAL(db_session)

        # Add the user
        await users_dal.add_user(sample_google_user_info)

        # Create a new session to verify the commit happened
        config = get_config()
        async with get_async_session(config.db) as new_session:
            new_users_dal = UsersDAL(new_session)
            user = await new_users_dal.get_user_by_email(sample_google_user_info.email)

            assert user is not None
            assert user.email == sample_google_user_info.email


class TestUsersDALGetUser:
    """Tests for retrieving users from the database."""

    async def test_get_user_by_email_existing(self, users_dal: UsersDAL, sample_google_user_info: GoogleUserInfo):
        """Test getting an existing user by email."""
        # Add the user
        await users_dal.add_user(sample_google_user_info)

        # Retrieve the user
        user = await users_dal.get_user_by_email(sample_google_user_info.email)

        # Verify user details
        assert user is not None
        assert isinstance(user, UsersTable)
        assert user.email == sample_google_user_info.email
        assert user.name == sample_google_user_info.name
        assert user.google_id == sample_google_user_info.google_id

    async def test_get_user_by_email_nonexistent(self, users_dal: UsersDAL):
        """Test getting a user that doesn't exist returns None."""
        # Try to get a user that doesn't exist
        user = await users_dal.get_user_by_email("nonexistent@example.com")

        # Should return None
        assert user is None

    async def test_update_user_preferred_language(self, users_dal: UsersDAL, sample_google_user_info: GoogleUserInfo):
        u = await users_dal.add_user(sample_google_user_info)
        assert u.preferred_language == "en"

        # Update the user's preferred language
        updated_user = await users_dal.update_user_preferred_language(u.id, "he")
        assert updated_user is not None
        assert updated_user.preferred_language == "he"

        u2 = await users_dal.get_user_by_id(u.id)
        assert u2 is not None
        assert u2.preferred_language == "he"
