from datetime import UTC, datetime
from typing import cast

import sqlalchemy as sa
from pydantic import computed_field
from sqlmodel import DateTime, Field, SQLModel


class BaseGuideMeTable(SQLModel):
    @computed_field
    @property
    def item_id(self) -> int:
        primary_column = self.__table__.primary_key.columns.keys()[0]  # type: ignore[unresolved-attribute]
        return cast(int, getattr(self, primary_column))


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
