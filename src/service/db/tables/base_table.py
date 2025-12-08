from datetime import UTC, datetime

import sqlalchemy as sa
from sqlmodel import DateTime, Field, SQLModel


class BaseGuideMeTable(SQLModel):
    pass


DefaultFieldType = Field(
    sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
    index=True,
    default_factory=lambda: datetime.now(UTC),
    nullable=False,
)


class AuditHistoryBaseTable(BaseGuideMeTable):
    created_at: datetime | None = DefaultFieldType
    updated_at: datetime | None = Field(
        sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
        index=True,
        default_factory=lambda: datetime.now(UTC),
        sa_column_kwargs={"onupdate": sa.func.now()},
        nullable=False,
    )
    deleted_at: datetime | None = Field(
        sa_type=DateTime(timezone=True),  # type: ignore[call-overload]
        index=True,
        nullable=True,
    )

    __mapper_args__ = {"eager_defaults": True}
