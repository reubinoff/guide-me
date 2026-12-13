"""
Tests for RefreshTokensDAL - Database Access Layer for refresh token operations.

Tests cover:
- Storing refresh tokens
- Getting tokens by hash and ID
- Marking tokens as used
- Revoking tokens (single, family, all user tokens)
- Getting active tokens for a user
- Cleanup of expired tokens
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.refresh_tokens_dal import RefreshTokensDAL
from service.db.users_dal import UsersDAL
from service.models.auth import GoogleUserInfo
from service.utils.init_db import get_async_session


@pytest.fixture
async def db_session() -> AsyncSession:
    """Create a database session for testing."""
    config = get_config()
    async with get_async_session(config.db) as session:
        yield session
        await session.rollback()


@pytest.fixture
async def refresh_tokens_dal(db_session: AsyncSession) -> RefreshTokensDAL:
    """Create RefreshTokensDAL instance for testing."""
    return RefreshTokensDAL(db_session)


@pytest.fixture
async def users_dal(db_session: AsyncSession) -> UsersDAL:
    """Create UsersDAL instance for testing."""
    return UsersDAL(db_session)


@pytest.fixture
async def test_user(users_dal: UsersDAL) -> int:
    """Create a test user and return their ID."""
    user_info = GoogleUserInfo(
        email=f"testuser_{uuid4().hex[:8]}@example.com",
        name="Test User",
        google_id=f"google_{uuid4().hex}",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )
    user = await users_dal.add_user(user_info)
    return user.id


class TestRefreshTokensDALStore:
    """Tests for storing refresh tokens."""

    async def test_store_refresh_token_creates_record(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test storing a new refresh token creates a database record."""
        token_id = uuid4()
        token_hash = "hashed_token_value_123"
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Store the token
        token_record = await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
            device_info="Mozilla/5.0 Test Browser",
        )

        # Verify the record was created
        assert token_record is not None
        assert token_record.id == token_id
        assert token_record.user_id == test_user
        assert token_record.token_hash == token_hash
        assert token_record.token_family == token_family
        assert token_record.device_info == "Mozilla/5.0 Test Browser"
        assert token_record.revoked_at is None
        assert token_record.revoked_reason is None


class TestRefreshTokensDALGet:
    """Tests for retrieving refresh tokens."""

    async def test_get_token_by_hash_finds_token(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test finding a token by its hash."""
        token_id = uuid4()
        token_hash = f"unique_hash_{uuid4().hex}"
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Store the token
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
        )

        # Find by hash
        found_token = await refresh_tokens_dal.get_token_by_hash(token_hash)

        assert found_token is not None
        assert found_token.id == token_id
        assert found_token.token_hash == token_hash

    async def test_get_token_by_hash_not_found_returns_none(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
    ):
        """Test that searching for non-existent hash returns None."""
        result = await refresh_tokens_dal.get_token_by_hash("nonexistent_hash")
        assert result is None

    async def test_get_token_by_id_finds_token(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test finding a token by its ID."""
        token_id = uuid4()
        token_hash = f"hash_{uuid4().hex}"
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Store the token
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
        )

        # Find by ID
        found_token = await refresh_tokens_dal.get_token_by_id(token_id)

        assert found_token is not None
        assert found_token.id == token_id


class TestRefreshTokensDALMarkUsed:
    """Tests for marking tokens as used."""

    async def test_mark_token_used_updates_timestamp(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that marking a token as used updates last_used_at."""
        token_id = uuid4()
        token_hash = f"hash_{uuid4().hex}"
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Store the token
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
        )

        # Verify last_used_at is initially None
        token_before = await refresh_tokens_dal.get_token_by_id(token_id)
        assert token_before.last_used_at is None

        # Mark as used
        await refresh_tokens_dal.mark_token_used(token_id)

        # Verify last_used_at is updated
        token_after = await refresh_tokens_dal.get_token_by_id(token_id)
        assert token_after.last_used_at is not None
        assert token_after.last_used_at <= datetime.now(UTC)


class TestRefreshTokensDALRevoke:
    """Tests for revoking refresh tokens."""

    async def test_revoke_token_sets_revoked_at_and_reason(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that revoking a token sets revoked_at and revoked_reason."""
        token_id = uuid4()
        token_hash = f"hash_{uuid4().hex}"
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Store the token
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
        )

        # Revoke the token
        result = await refresh_tokens_dal.revoke_token(token_id, "user_logout")

        assert result is True

        # Verify token is revoked
        token = await refresh_tokens_dal.get_token_by_id(token_id)
        assert token.revoked_at is not None
        assert token.revoked_reason == "user_logout"

    async def test_revoke_token_family_revokes_multiple_tokens(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that revoking a token family revokes all tokens in that family."""
        token_family = uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Create multiple tokens in the same family (simulating rotation)
        token_ids = []
        for _ in range(3):
            token_id = uuid4()
            token_ids.append(token_id)
            await refresh_tokens_dal.store_refresh_token(
                token_id=token_id,
                user_id=test_user,
                token_hash=f"hash_{uuid4().hex}",
                token_family=token_family,
                expires_at=expires_at,
            )

        # Revoke the entire family
        count = await refresh_tokens_dal.revoke_token_family(token_family, "theft_detected")

        assert count == 3

        # Verify all tokens are revoked
        for token_id in token_ids:
            token = await refresh_tokens_dal.get_token_by_id(token_id)
            assert token.revoked_at is not None
            assert token.revoked_reason == "theft_detected"

    async def test_revoke_user_tokens_revokes_all_user_tokens(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that revoking user tokens revokes all tokens for that user."""
        expires_at = datetime.now(UTC) + timedelta(days=90)

        # Create tokens in different families (simulating multiple devices)
        token_ids = []
        for _ in range(3):
            token_id = uuid4()
            token_ids.append(token_id)
            await refresh_tokens_dal.store_refresh_token(
                token_id=token_id,
                user_id=test_user,
                token_hash=f"hash_{uuid4().hex}",
                token_family=uuid4(),  # Different family each time
                expires_at=expires_at,
            )

        # Revoke all user tokens
        count = await refresh_tokens_dal.revoke_user_tokens(test_user, "logout_all")

        assert count == 3

        # Verify all tokens are revoked
        for token_id in token_ids:
            token = await refresh_tokens_dal.get_token_by_id(token_id)
            assert token.revoked_at is not None

    async def test_revoke_user_tokens_except_family_keeps_one(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that excluding a family keeps those tokens active."""
        expires_at = datetime.now(UTC) + timedelta(days=90)
        keep_family = uuid4()

        # Create token to keep
        keep_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=keep_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=keep_family,
            expires_at=expires_at,
        )

        # Create tokens to revoke
        revoke_token_ids = []
        for _ in range(2):
            token_id = uuid4()
            revoke_token_ids.append(token_id)
            await refresh_tokens_dal.store_refresh_token(
                token_id=token_id,
                user_id=test_user,
                token_hash=f"hash_{uuid4().hex}",
                token_family=uuid4(),
                expires_at=expires_at,
            )

        # Revoke all except the keep_family
        count = await refresh_tokens_dal.revoke_user_tokens(test_user, "logout_others", except_family=keep_family)

        assert count == 2

        # Verify kept token is still active
        kept_token = await refresh_tokens_dal.get_token_by_id(keep_token_id)
        assert kept_token.revoked_at is None

        # Verify other tokens are revoked
        for token_id in revoke_token_ids:
            token = await refresh_tokens_dal.get_token_by_id(token_id)
            assert token.revoked_at is not None


class TestRefreshTokensDALGetActive:
    """Tests for getting active tokens."""

    async def test_get_user_active_tokens_excludes_revoked_and_expired(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that get_user_active_tokens only returns non-revoked, non-expired tokens."""
        # Create active token
        active_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=active_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )

        # Create revoked token
        revoked_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=revoked_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )
        await refresh_tokens_dal.revoke_token(revoked_token_id, "test_revoke")

        # Create expired token
        expired_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=expired_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=1),  # Already expired
        )

        # Get active tokens
        active_tokens = await refresh_tokens_dal.get_user_active_tokens(test_user)

        # Should only contain the active token
        assert len(active_tokens) == 1
        assert active_tokens[0].id == active_token_id

    async def test_get_active_token_count_returns_correct_count(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that active token count is correct."""
        # Create 3 active tokens
        for _ in range(3):
            await refresh_tokens_dal.store_refresh_token(
                token_id=uuid4(),
                user_id=test_user,
                token_hash=f"hash_{uuid4().hex}",
                token_family=uuid4(),
                expires_at=datetime.now(UTC) + timedelta(days=90),
            )

        count = await refresh_tokens_dal.get_active_token_count(test_user)
        assert count == 3


class TestRefreshTokensDALCleanup:
    """Tests for cleaning up expired tokens."""

    async def test_cleanup_expired_tokens_deletes_old_records(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test that cleanup deletes tokens expired more than X days ago."""
        # Create an old expired token (expired 60 days ago)
        old_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=old_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=60),
        )

        # Create a recently expired token (expired 1 day ago)
        recent_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=recent_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=1),
        )

        # Create an active token
        active_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=active_token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )

        # Cleanup tokens expired more than 30 days ago
        deleted_count = await refresh_tokens_dal.cleanup_expired_tokens(days_old=30)

        # Should have deleted only the old token
        assert deleted_count == 1

        # Verify old token is gone
        old_token = await refresh_tokens_dal.get_token_by_id(old_token_id)
        assert old_token is None

        # Verify recent and active tokens still exist
        recent_token = await refresh_tokens_dal.get_token_by_id(recent_token_id)
        assert recent_token is not None

        active_token = await refresh_tokens_dal.get_token_by_id(active_token_id)
        assert active_token is not None


class TestRefreshTokensDALHelpers:
    """Tests for helper methods."""

    async def test_is_token_revoked_returns_true_for_revoked(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test is_token_revoked returns True for revoked tokens."""
        token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )
        await refresh_tokens_dal.revoke_token(token_id, "test")

        assert await refresh_tokens_dal.is_token_revoked(token_id) is True

    async def test_is_token_revoked_returns_false_for_active(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test is_token_revoked returns False for active tokens."""
        token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )

        assert await refresh_tokens_dal.is_token_revoked(token_id) is False

    async def test_is_token_expired_returns_true_for_expired(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test is_token_expired returns True for expired tokens."""
        token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=1),  # Expired
        )

        assert await refresh_tokens_dal.is_token_expired(token_id) is True

    async def test_is_token_expired_returns_false_for_valid(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: int,
    ):
        """Test is_token_expired returns False for non-expired tokens."""
        token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=token_id,
            user_id=test_user,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) + timedelta(days=90),
        )

        assert await refresh_tokens_dal.is_token_expired(token_id) is False
