from datetime import datetime
from uuid import UUID

from sqlmodel import DateTime, Field

from .base_table import AuditHistoryBaseTable


class RefreshTokensTable(AuditHistoryBaseTable, table=True):
    """Stores refresh tokens for JWT authentication with token rotation and family tracking."""

    __tablename__ = "refresh_tokens"

    id: UUID = Field(primary_key=True, description="Unique token identifier")
    user_id: int = Field(
        foreign_key="users.id",
        nullable=False,
        index=True,
        description="Owner of the token",
    )
    token_hash: str = Field(
        max_length=255,
        nullable=False,
        unique=True,
        index=True,
        description="Bcrypt hash of refresh token (NOT plaintext)",
    )
    token_family: UUID = Field(
        nullable=False,
        index=True,
        description="Identifies token lineage for theft detection",
    )
    device_info: str | None = Field(
        default=None,
        max_length=255,
        nullable=True,
        description="User agent / device identifier",
    )
    expires_at: datetime = Field(
        sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
        nullable=False,
        index=True,
        description="Token expiration timestamp",
    )
    last_used_at: datetime | None = Field(
        sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
        nullable=True,
        description="Last refresh time",
    )
    revoked_at: datetime | None = Field(
        sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
        nullable=True,
        index=True,
        description="When token was revoked (for logout)",
    )
    revoked_reason: str | None = Field(
        default=None,
        max_length=50,
        nullable=True,
        description="Why revoked: 'user_logout', 'theft_detected', 'admin_revoke', 'rotation'",
    )
