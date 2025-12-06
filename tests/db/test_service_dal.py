"""
Tests for ServiceDAL - Service Data Access Layer integration.

Tests cover:
- ServiceDAL initialization
- Access to UsersDAL through ServiceDAL
- Database session management
- Integration with dependency injection
"""

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.service_dal import ServiceDAL, get_service_dal
from service.db.users_dal import UsersDAL
from service.models.auth import GoogleUserInfo
from service.utils.init_db import get_async_session


@pytest.fixture
def sample_user_info() -> GoogleUserInfo:
    """Create sample user info for testing."""
    return GoogleUserInfo(
        email="servicedal@example.com",
        name="Service DAL Test User",
        google_id="google_service_dal_123",
        picture="https://example.com/service_photo.jpg",
        email_verified=True,
    )


class TestServiceDALInitialization:
    """Tests for ServiceDAL initialization and structure."""

    async def test_service_dal_initialization(self):
        """Test that ServiceDAL initializes correctly with a session."""
        config = get_config()
        async with get_async_session(config.db) as session:
            service_dal = ServiceDAL(session)

            assert service_dal is not None
            assert service_dal._session is session
            assert isinstance(service_dal.users_dal, UsersDAL)
            assert service_dal.users_dal.session is session

    async def test_get_service_dal_generator(self):
        """Test the get_service_dal async generator function."""
        async for service_dal in get_service_dal():
            assert service_dal is not None
            assert isinstance(service_dal, ServiceDAL)
            assert isinstance(service_dal.users_dal, UsersDAL)
            break  # Only test the first yield


class TestServiceDALOperations:
    """Tests for ServiceDAL operations and data access."""

    async def test_service_dal_users_dal_access(self, sample_user_info: GoogleUserInfo):
        """Test accessing UsersDAL through ServiceDAL."""
        config = get_config()
        async with get_async_session(config.db) as session:
            service_dal = ServiceDAL(session)

            # Add user through ServiceDAL's users_dal
            await service_dal.users_dal.add_user(sample_user_info)

            # Retrieve user through ServiceDAL's users_dal
            user = await service_dal.users_dal.get_user_by_email(sample_user_info.email)

            assert user is not None
            assert user.email == sample_user_info.email
            assert user.name == sample_user_info.name

    async def test_service_dal_session_commit(self, sample_user_info: GoogleUserInfo):
        """Test that ServiceDAL properly manages session commits."""
        config = get_config()

        # Use get_service_dal to ensure commit behavior
        async for service_dal in get_service_dal():
            await service_dal.users_dal.add_user(sample_user_info)
            break

        # Verify in a new session that the commit happened
        async with get_async_session(config.db) as new_session:
            new_dal = ServiceDAL(new_session)
            user = await new_dal.users_dal.get_user_by_email(sample_user_info.email)

            assert user is not None
            assert user.email == sample_user_info.email

    async def test_service_dal_multiple_operations(self, sample_user_info: GoogleUserInfo):
        """Test performing multiple operations through ServiceDAL."""
        config = get_config()
        async with get_async_session(config.db) as session:
            service_dal = ServiceDAL(session)

            # Add user
            await service_dal.users_dal.add_user(sample_user_info)

            # Update user
            updated_info = GoogleUserInfo(
                email=sample_user_info.email,
                name="Updated Service DAL User",
                google_id=sample_user_info.google_id,
                picture="https://example.com/updated_service_photo.jpg",
                email_verified=True,
            )
            await service_dal.users_dal.add_user(updated_info)

            # Retrieve updated user
            user = await service_dal.users_dal.get_user_by_email(sample_user_info.email)

            assert user is not None
            assert user.name == "Updated Service DAL User"
            assert user.picture == "https://example.com/updated_service_photo.jpg"
