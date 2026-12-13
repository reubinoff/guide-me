"""
Refresh Token Handler - Core security logic for refresh token operations.

This module implements OAuth 2.0 refresh token pattern with:
- Cryptographically secure token generation
- Bcrypt hashing for secure storage
- Token rotation on each use
- Token family tracking for theft detection
- Multi-device session support

SECURITY NOTES:
- Refresh tokens are NEVER logged (even partial strings)
- Tokens are stored hashed with bcrypt (cost factor 12)
- Token rotation prevents replay attacks
- Token family revocation detects and mitigates theft
"""

import hashlib
import secrets
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import bcrypt
import logfire

from service.config import JWTConfig
from service.db.refresh_tokens_dal import RefreshTokensDAL
from service.db.tables.refresh_tokens import RefreshTokensTable
from service.db.users_dal import UsersDAL
from service.logic.auth.jwt_handler import create_jwt_token
from service.models.auth import GoogleUserInfo, TokenPair


class RefreshTokenError(Exception):
    """Base exception for refresh token errors."""

    pass


class TokenExpiredError(RefreshTokenError):
    """Raised when a refresh token has expired."""

    pass


class TokenRevokedError(RefreshTokenError):
    """Raised when a refresh token has been revoked."""

    pass


class TokenNotFoundError(RefreshTokenError):
    """Raised when a refresh token is not found."""

    pass


class TokenTheftDetectedError(RefreshTokenError):
    """Raised when a potential token theft is detected (revoked token used)."""

    pass


def generate_refresh_token(length: int = 64) -> str:
    """
    Generate a cryptographically secure refresh token.

    Args:
        length: Number of bytes for the token (default 64)

    Returns:
        URL-safe base64 encoded token string
    """
    return secrets.token_urlsafe(length)


def hash_refresh_token(token: str, rounds: int = 12) -> str:
    """
    Hash a refresh token using bcrypt for secure storage.

    First applies SHA256 to create a fixed-length representation (bcrypt has 72 byte limit),
    then applies bcrypt for the actual secure hash.

    Args:
        token: Plain text refresh token
        rounds: Bcrypt cost factor (default 12 for production, use 4 for tests)

    Returns:
        Bcrypt hash string for database storage

    Note:
        Cost factor 12 is recommended for production security/performance balance.
        Use lower values (4) for testing to speed up test execution.
    """
    # First hash with SHA256 to get a fixed 64-character hex string
    # This is needed because bcrypt has a 72 byte limit
    sha256_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    # Then hash with bcrypt
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(sha256_hash.encode("utf-8"), salt).decode("utf-8")


def verify_refresh_token_hash(token: str, token_hash: str) -> bool:
    """
    Verify a refresh token against its stored hash.

    First applies SHA256 to match the hashing process, then verifies against bcrypt.

    Args:
        token: Plain text refresh token to verify
        token_hash: Bcrypt hash from database

    Returns:
        True if token matches hash, False otherwise

    Note:
        bcrypt.checkpw uses constant-time comparison to prevent timing attacks.
    """
    with suppress(ValueError, TypeError):
        # First hash with SHA256 to match the storage process
        sha256_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return bcrypt.checkpw(sha256_hash.encode("utf-8"), token_hash.encode("utf-8"))
    return False


async def create_refresh_token_entry(
    user_id: int,
    refresh_tokens_dal: RefreshTokensDAL,
    jwt_config: JWTConfig,
    device_info: str | None = None,
    token_family: UUID | None = None,
) -> tuple[str, RefreshTokensTable]:
    """
    Create a new refresh token and store it in the database.

    Args:
        user_id: User ID who owns this token
        refresh_tokens_dal: DAL instance for database operations
        jwt_config: JWT configuration with expiration settings
        device_info: Optional device/browser information
        token_family: Token family for rotation (None creates new family)

    Returns:
        Tuple of (plain_text_token, token_record)
        The plain text token is returned to the client.
        The token_record contains the hashed version stored in DB.
    """
    # Generate the token
    plain_token = generate_refresh_token(jwt_config.refresh_token_length)
    token_hash = hash_refresh_token(plain_token, rounds=jwt_config.bcrypt_rounds)

    # Create new family if not provided (first login) or use existing (rotation)
    family = token_family or uuid4()
    token_id = uuid4()

    # Calculate expiration
    expires_at = datetime.now(UTC) + timedelta(days=jwt_config.refresh_token_expiration_days)

    # Store in database
    token_record = await refresh_tokens_dal.store_refresh_token(
        token_id=token_id,
        user_id=user_id,
        token_hash=token_hash,
        token_family=family,
        expires_at=expires_at,
        device_info=device_info,
    )

    logfire.info(
        "Refresh token created",
        extra={"user_id": user_id, "token_family": str(family)},
    )

    return plain_token, token_record


async def verify_and_rotate_refresh_token(
    token: str,
    refresh_tokens_dal: RefreshTokensDAL,
    users_dal: UsersDAL,
    jwt_config: JWTConfig,
    device_info: str | None = None,
) -> TokenPair:
    """
    Verify a refresh token and rotate it (issue new pair).

    This is the CRITICAL SECURITY FUNCTION for token refresh.

    Flow:
    1. Find all tokens and check if token matches any hash
    2. If token not found: Return 401 (token invalid or already rotated)
    3. If token is revoked:
       a. If revoked due to "rotation" AND within grace period: Find latest active token
          in the family and return new tokens based on it (handles edge cases like
          page reload during token refresh)
       b. Otherwise: TOKEN THEFT DETECTED - revoke entire family, return 401
    4. If token is expired: Revoke token, return 401
    5. Token is valid:
       - Mark current token as used
       - Create NEW refresh token in same family (rotation)
       - Create NEW access token
       - Revoke OLD refresh token
       - Return (access_token, new_refresh_token)

    Args:
        token: The refresh token to verify
        refresh_tokens_dal: DAL instance for database operations
        users_dal: DAL instance for user operations
        jwt_config: JWT configuration
        device_info: Optional device info for the new token

    Returns:
        TokenPair with new access and refresh tokens

    Raises:
        TokenNotFoundError: Token not found in database
        TokenTheftDetectedError: Revoked token was used (potential theft)
        TokenExpiredError: Token has expired
    """
    # Find the token by checking all user tokens
    # We need to iterate and check hashes since we store hashed tokens
    token_record = await find_token_by_value(token, refresh_tokens_dal)

    if token_record is None:
        # Token not found - could be already rotated or invalid
        logfire.warn("Refresh token not found or already rotated")
        raise TokenNotFoundError("Invalid refresh token")

    # Check if token is revoked
    if token_record.revoked_at is not None:
        # Token is revoked - check if we're within the grace period for rotation
        # This handles edge cases like page reload during token refresh (PWA service worker updates)
        grace_period = timedelta(seconds=jwt_config.rotation_grace_period_seconds)
        time_since_revocation = datetime.now(UTC) - token_record.revoked_at

        if token_record.revoked_reason == "rotation" and time_since_revocation <= grace_period:
            # Within grace period - this is likely a client that didn't receive the new token
            # (e.g., page reloaded during refresh due to service worker update)
            logfire.info(
                "Revoked token used within grace period, finding latest active token",
                extra={
                    "user_id": token_record.user_id,
                    "token_family": str(token_record.token_family),
                    "seconds_since_revocation": time_since_revocation.total_seconds(),
                },
            )

            # Find the latest active token in the same family
            latest_token = await refresh_tokens_dal.get_latest_active_token_in_family(token_record.token_family)

            if latest_token is not None:
                # Found an active token in the family - use it to generate new tokens
                # We need to rotate this token as well (the client is now using this session)
                await refresh_tokens_dal.mark_token_used(latest_token.id)
                await refresh_tokens_dal.revoke_token(latest_token.id, reason="rotation")

                # Create new refresh token in the same family
                new_refresh_token, new_token_record = await create_refresh_token_entry(
                    user_id=latest_token.user_id,
                    refresh_tokens_dal=refresh_tokens_dal,
                    jwt_config=jwt_config,
                    device_info=device_info or latest_token.device_info,
                    token_family=latest_token.token_family,
                )

                # Get user info and create new access token
                user = await users_dal.get_user_by_id(latest_token.user_id)
                if user is None:
                    raise TokenNotFoundError("User not found for token")

                user_info = GoogleUserInfo(
                    email=user.email,
                    name=user.name,
                    google_id=user.google_id,
                    picture=user.picture,
                    email_verified=True,
                )

                access_token = create_jwt_token(
                    user_info,
                    jwt_config,
                    user_id=user.id,
                    preferred_language=user.preferred_language,
                )

                logfire.info(
                    "Token recovered via grace period mechanism",
                    extra={
                        "user_id": latest_token.user_id,
                        "token_family": str(latest_token.token_family),
                    },
                )

                # Format refresh token with ID prefix for lookup
                formatted_refresh_token = f"{new_token_record.id}.{new_refresh_token}"

                return TokenPair(
                    access_token=access_token,
                    refresh_token=formatted_refresh_token,
                    expires_in=jwt_config.access_token_expiration_minutes * 60,
                )

            # No active token found in family - fall through to theft detection
            logfire.warn(
                "Grace period token reuse but no active token in family",
                extra={
                    "user_id": token_record.user_id,
                    "token_family": str(token_record.token_family),
                },
            )

        # Outside grace period or not a rotation revocation - treat as theft
        logfire.error(
            "SECURITY ALERT: Revoked refresh token used - potential theft detected",
            extra={
                "user_id": token_record.user_id,
                "token_family": str(token_record.token_family),
                "revoked_reason": token_record.revoked_reason,
                "seconds_since_revocation": (
                    (datetime.now(UTC) - token_record.revoked_at).total_seconds() if token_record.revoked_at else None
                ),
            },
        )
        # Revoke entire token family
        await refresh_tokens_dal.revoke_token_family(
            token_record.token_family,
            reason="theft_detected",
        )
        raise TokenTheftDetectedError("Security alert: potential token theft detected")

    # Check if token is expired
    if token_record.expires_at < datetime.now(UTC):
        # Token expired - revoke it and return error
        await refresh_tokens_dal.revoke_token(token_record.id, reason="expired")
        logfire.info(
            "Refresh token expired",
            extra={"user_id": token_record.user_id},
        )
        raise TokenExpiredError("Refresh token has expired")

    # Token is valid! Perform rotation
    # 1. Mark current token as used
    await refresh_tokens_dal.mark_token_used(token_record.id)

    # 2. Revoke the old token (rotation)
    await refresh_tokens_dal.revoke_token(token_record.id, reason="rotation")

    # 3. Create new refresh token in the same family
    new_refresh_token, new_token_record = await create_refresh_token_entry(
        user_id=token_record.user_id,
        refresh_tokens_dal=refresh_tokens_dal,
        jwt_config=jwt_config,
        device_info=device_info or token_record.device_info,
        token_family=token_record.token_family,
    )

    # 4. Get user info and create new access token
    user = await users_dal.get_user_by_id(token_record.user_id)
    if user is None:
        raise TokenNotFoundError("User not found for token")

    user_info = GoogleUserInfo(
        email=user.email,
        name=user.name,
        google_id=user.google_id,
        picture=user.picture,
        email_verified=True,
    )

    # Create access token with user_id
    access_token = create_jwt_token(
        user_info,
        jwt_config,
        user_id=user.id,
        preferred_language=user.preferred_language,
    )

    logfire.info(
        "Refresh token rotated successfully",
        extra={
            "user_id": token_record.user_id,
            "token_family": str(token_record.token_family),
        },
    )

    # Format refresh token with ID prefix for lookup
    formatted_refresh_token = f"{new_token_record.id}.{new_refresh_token}"

    return TokenPair(
        access_token=access_token,
        refresh_token=formatted_refresh_token,
        expires_in=jwt_config.access_token_expiration_minutes * 60,  # Convert to seconds
    )


async def find_token_by_value(
    token: str,
    refresh_tokens_dal: RefreshTokensDAL,
) -> RefreshTokensTable | None:
    """
    Find a token record by parsing the token string and verifying the hash.

    The token format is expected to be: {token_id}.{random_secret}
    This allows O(1) lookup by token_id, followed by secure hash verification.

    Args:
        token: The full refresh token string
        refresh_tokens_dal: DAL instance

    Returns:
        The token record if found and valid, None otherwise
    """
    # Parse token format: {token_id}.{secret_part}
    if "." not in token:
        return None

    parts = token.split(".", 1)
    if len(parts) != 2:
        return None

    try:
        token_id = UUID(parts[0])
    except ValueError:
        return None

    secret_part = parts[1]

    # Get token by ID
    token_record = await refresh_tokens_dal.get_token_by_id(token_id)
    if token_record is None:
        return None

    # Verify the secret part against the stored hash
    if not verify_refresh_token_hash(secret_part, token_record.token_hash):
        return None

    return token_record


async def revoke_token_family(
    family_id: UUID,
    reason: str,
    refresh_tokens_dal: RefreshTokensDAL,
) -> int:
    """
    Revoke all tokens in a token family.

    Used when:
    - Theft is detected (revoked token was used)
    - User requests to logout from all devices of a specific session chain

    Args:
        family_id: The token family UUID
        reason: Reason for revocation
        refresh_tokens_dal: DAL instance

    Returns:
        Number of tokens revoked
    """
    count = await refresh_tokens_dal.revoke_token_family(family_id, reason)
    logfire.info(
        "Token family revoked",
        extra={"family_id": str(family_id), "reason": reason, "count": count},
    )
    return count


async def revoke_user_tokens(
    user_id: int,
    reason: str,
    refresh_tokens_dal: RefreshTokensDAL,
    except_family: UUID | None = None,
) -> int:
    """
    Revoke all tokens for a user.

    Used when:
    - User logs out from all devices
    - User changes password
    - Admin revokes user access

    Args:
        user_id: The user ID
        reason: Reason for revocation
        refresh_tokens_dal: DAL instance
        except_family: Optional family to exclude (for "logout other devices")

    Returns:
        Number of tokens revoked
    """
    count = await refresh_tokens_dal.revoke_user_tokens(user_id, reason, except_family)
    logfire.info(
        "User tokens revoked",
        extra={"user_id": user_id, "reason": reason, "count": count},
    )
    return count


async def cleanup_expired_tokens(
    refresh_tokens_dal: RefreshTokensDAL,
    days_old: int = 30,
) -> int:
    """
    Clean up expired tokens from the database.

    Should be run periodically (e.g., daily cron job).

    Args:
        refresh_tokens_dal: DAL instance
        days_old: Delete tokens expired more than this many days ago

    Returns:
        Number of tokens deleted
    """
    count = await refresh_tokens_dal.cleanup_expired_tokens(days_old)
    logfire.info("Expired tokens cleaned up", extra={"count": count, "days_old": days_old})
    return count


async def create_token_pair_for_user(
    user_info: GoogleUserInfo,
    user_id: int,
    refresh_tokens_dal: RefreshTokensDAL,
    jwt_config: JWTConfig,
    device_info: str | None = None,
) -> TokenPair:
    """
    Create a complete token pair (access + refresh) for a user.

    Used during:
    - Initial login/OAuth callback
    - Token refresh

    Args:
        user_info: User information for JWT claims
        user_id: Database user ID
        refresh_tokens_dal: DAL instance
        jwt_config: JWT configuration
        device_info: Optional device info

    Returns:
        TokenPair with access_token, refresh_token, and expires_in
    """
    # Create access token
    # Preferred language will be resolved from the user record when issuing tokens.
    access_token = create_jwt_token(user_info, jwt_config, user_id=user_id)

    # Create refresh token
    refresh_token_plain, token_record = await create_refresh_token_entry(
        user_id=user_id,
        refresh_tokens_dal=refresh_tokens_dal,
        jwt_config=jwt_config,
        device_info=device_info,
    )

    # Format refresh token with ID prefix for lookup
    formatted_refresh_token = f"{token_record.id}.{refresh_token_plain}"

    return TokenPair(
        access_token=access_token,
        refresh_token=formatted_refresh_token,
        expires_in=jwt_config.access_token_expiration_minutes * 60,
    )
