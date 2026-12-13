from pydantic_extra_types.language_code import LanguageAlpha2
from sqlalchemy import Column, Index, LargeBinary, text
from sqlalchemy.orm import deferred
from sqlmodel import Field

from service.db.tables.base_table import AuditHistoryBaseTable


class GenAiResultsTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "gen_ai_results"
    __table_args__ = (
        Index(
            "uq_gen_ai_results_place_language_active",
            "place_id",
            "language",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )
    id: int = Field(default=None, primary_key=True)
    place_id: int = Field(nullable=False, foreign_key="places.id", description="Place ID", index=True)
    summary: str = Field(nullable=False, description="Summary")
    language: LanguageAlpha2 = Field(nullable=False, description="Language", index=True)

    guide_text_speech: str | None = Field(default=None, nullable=True, description="Guide speech text")
    guide_speech: bytes | None = Field(  # type: ignore[call-overload]
        default=None,
        sa_column=deferred(Column(LargeBinary, nullable=True)),  # ty: ignore[invalid-argument-type]
        description="Audio binary data",
    )
    guide_duration_seconds: float = Field(default=0, nullable=True, description="Guide speech duration in seconds")
