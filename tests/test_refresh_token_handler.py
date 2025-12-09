"""
Tests for refresh_token_handler - Core security logic for refresh tokens.

Tests cover:
- Token generation and uniqueness
- Token hashing with bcrypt
- Token verification
- Token rotation flow
- Theft detection scenarios
- Token family revocation
- User token revocation
- Expired token cleanup
"""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlmodel.ext.asyncio.session import AsyncSession

from service.config import get_config
from service.db.refresh_tokens_dal import RefreshTokensDAL
from service.db.users_dal import UsersDAL
from service.logic.auth.refresh_token_handler import (
    TokenNotFoundError,
    TokenTheftDetectedError,
    cleanup_expired_tokens,
    create_refresh_token_entry,
    create_token_pair_for_user,
    generate_refresh_token,
    hash_refresh_token,
    revoke_token_family,
    revoke_user_tokens,
    verify_and_rotate_refresh_token,
    verify_refresh_token_hash,
)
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
async def test_user(users_dal: UsersDAL) -> tuple[int, GoogleUserInfo]:
    """Create a test user and return their ID and info."""
    user_info = GoogleUserInfo(
        email=f"testuser_{uuid4().hex[:8]}@example.com",
        name="Test User",
        google_id=f"google_{uuid4().hex}",
        picture="https://example.com/photo.jpg",
        email_verified=True,
    )
    user = await users_dal.add_user(user_info)
    return user.id, user_info


class TestTokenGeneration:
    """Tests for token generation functions."""

    def test_generate_refresh_token_length_and_uniqueness(self):
        """Test that generated tokens have correct length and are unique."""
        token1 = generate_refresh_token(64)
        token2 = generate_refresh_token(64)

        # Tokens should be non-empty
        assert len(token1) > 0
        assert len(token2) > 0

        # Tokens should be unique
        assert token1 != token2

        # URL-safe base64 encoding produces ~4/3 * bytes characters
        # 64 bytes -> ~86 characters
        assert len(token1) >= 64

    def test_generate_refresh_token_different_lengths(self):
        """Test that different lengths produce different sized tokens."""
        short_token = generate_refresh_token(32)
        long_token = generate_refresh_token(128)

        assert len(long_token) > len(short_token)


class TestTokenHashing:
    """Tests for token hashing functions."""

    def test_hash_refresh_token_produces_bcrypt_hash(self):
        """Test that hashing produces a bcrypt hash."""
        token = "test_token_123"
        hashed = hash_refresh_token(token)

        # Bcrypt hashes start with $2b$
        assert hashed.startswith("$2b$")
        # Bcrypt hash has fixed length
        assert len(hashed) == 60

    def test_hash_refresh_token_different_hashes_same_token(self):
        """Test that same token produces different hashes (salt)."""
        token = "test_token_123"
        hash1 = hash_refresh_token(token)
        hash2 = hash_refresh_token(token)

        # Hashes should be different due to random salt
        assert hash1 != hash2

    def test_verify_refresh_token_hash_correct_token(self):
        """Test verification with correct token."""
        token = "my_secret_token"
        hashed = hash_refresh_token(token)

        assert verify_refresh_token_hash(token, hashed) is True

    def test_verify_refresh_token_hash_wrong_token(self):
        """Test verification with wrong token."""
        token = "my_secret_token"
        wrong_token = "wrong_token"
        hashed = hash_refresh_token(token)

        assert verify_refresh_token_hash(wrong_token, hashed) is False

    def test_verify_refresh_token_hash_invalid_hash(self):
        """Test verification with invalid hash format."""
        token = "my_secret_token"
        invalid_hash = "not_a_valid_hash"

        assert verify_refresh_token_hash(token, invalid_hash) is False


class TestCreateRefreshTokenEntry:
    """Tests for creating refresh token entries."""

    async def test_create_refresh_token_entry_stores_hashed(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that created tokens are stored with hashed values."""
        user_id, _ = test_user
        config = get_config()

        plain_token, token_record = await create_refresh_token_entry(
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="Test Device",
        )

        # Plain token should be returned
        assert len(plain_token) > 0

        # Token record should have bcrypt hash
        assert token_record.token_hash.startswith("$2b$")

        # Plain token should NOT equal stored hash
        assert plain_token != token_record.token_hash

        # Verification should work
        assert verify_refresh_token_hash(plain_token, token_record.token_hash) is True

    async def test_create_refresh_token_entry_with_family(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test creating token with existing family (rotation)."""
        user_id, _ = test_user
        config = get_config()
        existing_family = uuid4()

        _, token_record = await create_refresh_token_entry(
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
            token_family=existing_family,
        )

        assert token_record.token_family == existing_family


class TestCreateTokenPairForUser:
    """Tests for creating complete token pairs."""

    async def test_create_token_pair_returns_both_tokens(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that token pair contains both access and refresh tokens."""
        user_id, user_info = test_user
        config = get_config()

        token_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
            device_info="Test Device",
        )

        # Both tokens should be present
        assert token_pair.access_token
        assert token_pair.refresh_token

        # Refresh token should be formatted with ID prefix
        assert "." in token_pair.refresh_token

        # Expires in should be set
        assert token_pair.expires_in == config.jwt.access_token_expiration_minutes * 60


class TestVerifyAndRotateRefreshToken:
    """Tests for token verification and rotation."""

    async def test_verify_and_rotate_success_creates_new_token(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        users_dal: UsersDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test successful token rotation."""
        user_id, user_info = test_user
        config = get_config()

        # Create initial token pair
        initial_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Rotate the token
        new_pair = await verify_and_rotate_refresh_token(
            token=initial_pair.refresh_token,
            refresh_tokens_dal=refresh_tokens_dal,
            users_dal=users_dal,
            jwt_config=config.jwt,
        )

        # Should get new tokens
        assert new_pair.access_token
        assert new_pair.refresh_token

        # New refresh token should be different
        assert new_pair.refresh_token != initial_pair.refresh_token

    async def test_verify_and_rotate_old_token_revoked(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        users_dal: UsersDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that old token is revoked after rotation."""
        user_id, user_info = test_user
        config = get_config()

        # Create initial token pair
        initial_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Rotate the token
        await verify_and_rotate_refresh_token(
            token=initial_pair.refresh_token,
            refresh_tokens_dal=refresh_tokens_dal,
            users_dal=users_dal,
            jwt_config=config.jwt,
        )

        # Old token should no longer work (will raise TokenNotFoundError or TokenTheftDetectedError)
        with pytest.raises((TokenNotFoundError, TokenTheftDetectedError)):
            await verify_and_rotate_refresh_token(
                token=initial_pair.refresh_token,
                refresh_tokens_dal=refresh_tokens_dal,
                users_dal=users_dal,
                jwt_config=config.jwt,
            )

    async def test_verify_and_rotate_nonexistent_token_returns_error(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        users_dal: UsersDAL,
    ):
        """Test that non-existent token raises error."""
        config = get_config()
        fake_token = f"{uuid4()}.fake_secret_token"

        with pytest.raises(TokenNotFoundError):
            await verify_and_rotate_refresh_token(
                token=fake_token,
                refresh_tokens_dal=refresh_tokens_dal,
                users_dal=users_dal,
                jwt_config=config.jwt,
            )

    async def test_verify_and_rotate_invalid_token_format(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        users_dal: UsersDAL,
    ):
        """Test that invalid token format raises error."""
        config = get_config()
        invalid_token = "invalid_token_without_dot"

        with pytest.raises(TokenNotFoundError):
            await verify_and_rotate_refresh_token(
                token=invalid_token,
                refresh_tokens_dal=refresh_tokens_dal,
                users_dal=users_dal,
                jwt_config=config.jwt,
            )


class TestTheftDetection:
    """Tests for token theft detection."""

    async def test_verify_and_rotate_revoked_token_triggers_theft_detection(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        users_dal: UsersDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """
        Test theft detection scenario:
        1. User gets token
        2. Token is rotated (simulating attacker using stolen token)
        3. Original user tries to use old token
        4. System detects theft and revokes entire family
        """
        user_id, user_info = test_user
        config = get_config()

        # Step 1: User gets initial token
        initial_pair = await create_token_pair_for_user(
            user_info=user_info,
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Step 2: Attacker uses stolen token (rotation happens)
        attacker_pair = await verify_and_rotate_refresh_token(
            token=initial_pair.refresh_token,
            refresh_tokens_dal=refresh_tokens_dal,
            users_dal=users_dal,
            jwt_config=config.jwt,
        )

        # Step 3: Original user tries to use old token - THEFT DETECTED
        with pytest.raises(TokenTheftDetectedError):
            await verify_and_rotate_refresh_token(
                token=initial_pair.refresh_token,
                refresh_tokens_dal=refresh_tokens_dal,
                users_dal=users_dal,
                jwt_config=config.jwt,
            )

        # Step 4: Attacker's token should also be revoked now
        with pytest.raises((TokenNotFoundError, TokenTheftDetectedError)):
            await verify_and_rotate_refresh_token(
                token=attacker_pair.refresh_token,
                refresh_tokens_dal=refresh_tokens_dal,
                users_dal=users_dal,
                jwt_config=config.jwt,
            )


class TestTokenRevocation:
    """Tests for token revocation functions."""

    async def test_revoke_token_family_revokes_all_family_tokens(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that family revocation revokes all tokens in family."""
        user_id, user_info = test_user
        config = get_config()
        family_id = uuid4()

        # Create multiple tokens in same family
        for _ in range(3):
            await create_refresh_token_entry(
                user_id=user_id,
                refresh_tokens_dal=refresh_tokens_dal,
                jwt_config=config.jwt,
                token_family=family_id,
            )

        # Revoke the family
        count = await revoke_token_family(
            family_id=family_id,
            reason="test_revocation",
            refresh_tokens_dal=refresh_tokens_dal,
        )

        assert count == 3

        # No active tokens should remain
        active_tokens = await refresh_tokens_dal.get_user_active_tokens(user_id)
        family_tokens = [t for t in active_tokens if t.token_family == family_id]
        assert len(family_tokens) == 0

    async def test_revoke_user_tokens_revokes_all_user_tokens(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that user revocation revokes all user tokens."""
        user_id, user_info = test_user
        config = get_config()

        # Create tokens in different families
        for _ in range(3):
            await create_refresh_token_entry(
                user_id=user_id,
                refresh_tokens_dal=refresh_tokens_dal,
                jwt_config=config.jwt,
            )

        # Revoke all user tokens
        count = await revoke_user_tokens(
            user_id=user_id,
            reason="logout_all",
            refresh_tokens_dal=refresh_tokens_dal,
        )

        assert count == 3

        # No active tokens should remain
        active_tokens = await refresh_tokens_dal.get_user_active_tokens(user_id)
        assert len(active_tokens) == 0

    async def test_revoke_user_tokens_except_family_keeps_one_family(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that excluding a family keeps those tokens."""
        user_id, user_info = test_user
        config = get_config()

        # Create token to keep
        _, keep_token = await create_refresh_token_entry(
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
        )
        keep_family = keep_token.token_family

        # Create tokens to revoke
        for _ in range(2):
            await create_refresh_token_entry(
                user_id=user_id,
                refresh_tokens_dal=refresh_tokens_dal,
                jwt_config=config.jwt,
            )

        # Revoke all except one family
        count = await revoke_user_tokens(
            user_id=user_id,
            reason="logout_others",
            refresh_tokens_dal=refresh_tokens_dal,
            except_family=keep_family,
        )

        assert count == 2

        # Only the kept family should have active tokens
        active_tokens = await refresh_tokens_dal.get_user_active_tokens(user_id)
        assert len(active_tokens) == 1
        assert active_tokens[0].token_family == keep_family


class TestExpiredTokenCleanup:
    """Tests for expired token cleanup."""

    async def test_cleanup_expired_tokens_deletes_old_only(
        self,
        refresh_tokens_dal: RefreshTokensDAL,
        test_user: tuple[int, GoogleUserInfo],
    ):
        """Test that cleanup only deletes old expired tokens."""
        user_id, _ = test_user

        # Create an old expired token (manually setting expires_at)
        old_token_id = uuid4()
        await refresh_tokens_dal.store_refresh_token(
            token_id=old_token_id,
            user_id=user_id,
            token_hash=f"hash_{uuid4().hex}",
            token_family=uuid4(),
            expires_at=datetime.now(UTC) - timedelta(days=60),
        )

        # Create a recent token
        config = get_config()
        await create_refresh_token_entry(
            user_id=user_id,
            refresh_tokens_dal=refresh_tokens_dal,
            jwt_config=config.jwt,
        )

        # Run cleanup
        deleted = await cleanup_expired_tokens(
            refresh_tokens_dal=refresh_tokens_dal,
            days_old=30,
        )

        assert deleted == 1

        # Old token should be gone
        old_token = await refresh_tokens_dal.get_token_by_id(old_token_id)
        assert old_token is None
