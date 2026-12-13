from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlmodel import and_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.refresh_tokens import RefreshTokensTable


class RefreshTokensDAL:
    """Data Access Layer for refresh token operations."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def store_refresh_token(
        self,
        token_id: UUID,
        user_id: int,
        token_hash: str,
        token_family: UUID,
        expires_at: datetime,
        device_info: str | None = None,
    ) -> RefreshTokensTable:
        """Store a new refresh token in the database."""
        token_record = RefreshTokensTable(
            id=token_id,
            user_id=user_id,
            token_hash=token_hash,
            token_family=token_family,
            expires_at=expires_at,
            device_info=device_info,
        )
        self.session.add(token_record)
        await self.session.commit()
        return token_record

    async def get_token_by_hash(self, token_hash: str) -> RefreshTokensTable | None:
        """Find a token by its hash."""
        result = await self.session.exec(select(RefreshTokensTable).where(RefreshTokensTable.token_hash == token_hash))
        return result.first()

    async def get_token_by_id(self, token_id: UUID) -> RefreshTokensTable | None:
        """Find a token by its ID."""
        result = await self.session.exec(select(RefreshTokensTable).where(RefreshTokensTable.id == token_id))
        return result.first()

    async def mark_token_used(self, token_id: UUID) -> None:
        """Update the last_used_at timestamp for a token."""
        token = await self.get_token_by_id(token_id)
        if token:
            token.last_used_at = datetime.now(UTC)
            self.session.add(token)
            await self.session.flush()

    async def revoke_token(self, token_id: UUID, reason: str) -> bool:
        """
        Revoke a single token.

        Args:
            token_id: The token ID to revoke
            reason: Reason for revocation (e.g., 'user_logout', 'theft_detected', 'rotation')

        Returns:
            True if token was found and revoked, False otherwise
        """
        token = await self.get_token_by_id(token_id)
        if token:
            token.revoked_at = datetime.now(UTC)
            token.revoked_reason = reason
            self.session.add(token)
            await self.session.flush()
            return True
        return False

    async def revoke_token_family(self, family_id: UUID, reason: str) -> int:
        """
        Revoke all tokens in a token family.

        Used when theft is detected (a revoked token was used).

        Args:
            family_id: The token family ID
            reason: Reason for revocation (e.g., 'theft_detected')

        Returns:
            Number of tokens revoked
        """
        result = await self.session.exec(
            select(RefreshTokensTable).where(
                and_(
                    RefreshTokensTable.token_family == family_id,
                    RefreshTokensTable.revoked_at.is_(None),  # type: ignore[union-attr]
                )
            )
        )
        tokens = result.all()
        now = datetime.now(UTC)

        for token in tokens:
            token.revoked_at = now
            token.revoked_reason = reason
            self.session.add(token)

        await self.session.flush()
        return len(tokens)

    async def revoke_user_tokens(
        self,
        user_id: int,
        reason: str,
        except_family: UUID | None = None,
    ) -> int:
        """
        Revoke all tokens for a user, optionally excluding a specific family.

        Args:
            user_id: The user ID
            reason: Reason for revocation
            except_family: Optional token family to exclude (for "logout other devices")

        Returns:
            Number of tokens revoked
        """
        conditions = [
            RefreshTokensTable.user_id == user_id,
            RefreshTokensTable.revoked_at.is_(None),  # type: ignore[union-attr]
        ]

        if except_family:
            conditions.append(RefreshTokensTable.token_family != except_family)

        result = await self.session.exec(select(RefreshTokensTable).where(and_(*conditions)))
        tokens = result.all()
        now = datetime.now(UTC)

        for token in tokens:
            token.revoked_at = now
            token.revoked_reason = reason
            self.session.add(token)

        await self.session.flush()
        return len(tokens)

    async def get_user_active_tokens(self, user_id: int) -> Sequence[RefreshTokensTable]:
        """
        Get all active (non-revoked, non-expired) tokens for a user.

        Used for listing active sessions.
        """
        now = datetime.now(UTC)
        result = await self.session.exec(
            select(RefreshTokensTable).where(
                and_(
                    RefreshTokensTable.user_id == user_id,
                    RefreshTokensTable.revoked_at.is_(None),  # type: ignore[union-attr]
                    RefreshTokensTable.expires_at > now,
                )
            )
        )
        return result.all()

    async def get_active_token_count(self, user_id: int) -> int:
        """Get the count of active tokens for a user."""
        tokens = await self.get_user_active_tokens(user_id)
        return len(tokens)

    async def cleanup_expired_tokens(self, days_old: int = 30) -> int:
        """
        Delete tokens that expired more than days_old days ago.

        This is a cleanup job to prevent the table from growing indefinitely.

        Args:
            days_old: Delete tokens expired more than this many days ago

        Returns:
            Number of tokens deleted
        """
        cutoff_date = datetime.now(UTC) - timedelta(days=days_old)
        result = await self.session.exec(select(RefreshTokensTable).where(RefreshTokensTable.expires_at < cutoff_date))
        tokens = result.all()

        for token in tokens:
            await self.session.delete(token)

        await self.session.flush()
        return len(tokens)

    async def is_token_revoked(self, token_id: UUID) -> bool:
        """Check if a token has been revoked."""
        token = await self.get_token_by_id(token_id)
        if token is None:
            return True  # Treat non-existent tokens as revoked
        return token.revoked_at is not None

    async def is_token_expired(self, token_id: UUID) -> bool:
        """Check if a token has expired."""
        token = await self.get_token_by_id(token_id)
        if token is None:
            return True  # Treat non-existent tokens as expired
        return token.expires_at < datetime.now(UTC)

    async def get_latest_active_token_in_family(
        self,
        family_id: UUID,
    ) -> RefreshTokensTable | None:
        """
        Get the most recently created active (non-revoked, non-expired) token in a family.

        Used for grace period handling during token rotation - if an old token is used
        within the grace period after rotation, we can find and use the newer token.

        Args:
            family_id: The token family ID

        Returns:
            The latest active token in the family, or None if no active token exists
        """
        now = datetime.now(UTC)
        result = await self.session.exec(
            select(RefreshTokensTable)
            .where(
                and_(
                    RefreshTokensTable.token_family == family_id,
                    RefreshTokensTable.revoked_at.is_(None),  # type: ignore[union-attr]
                    RefreshTokensTable.expires_at > now,
                )
            )
            .order_by(RefreshTokensTable.created_at.desc())  # type: ignore[union-attr]
        )
        return result.first()
