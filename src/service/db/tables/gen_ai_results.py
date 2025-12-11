from pydantic_extra_types.language_code import LanguageAlpha2
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import deferred
from sqlmodel import Column, Field, LargeBinary, String

from service.db.tables.base_table import AuditHistoryBaseTable


class GenAiResultsTable(AuditHistoryBaseTable, table=True):
    __tablename__ = "gen_ai_results"
    id: int = Field(primary_key=True)
    place_id: int = Field(nullable=False, foreign_key="places.id", description="Place ID", index=True)
    summary: str = Field(nullable=False, description="Summary")
    highlights: list[str] = Field(sa_type=ARRAY(String), nullable=False, description="Highlights")
    language: LanguageAlpha2 = Field(nullable=False, description="Language", index=True)

    guide_text_speech: str | None = Field(default=None, nullable=True, description="Guide speech text")
    guide_speech: bytes | None = Field(
        default=None, sa_column=deferred(Column(LargeBinary, nullable=True)), description="Audio binary data"
    )
    guide_duration_seconds: float = Field(default=0, nullable=True, description="Guide speech duration in seconds")
