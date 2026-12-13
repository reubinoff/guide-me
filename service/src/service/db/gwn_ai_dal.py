from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import logfire
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.tables.gen_ai_results import GenAiResultsTable

if TYPE_CHECKING:
    pass


class GenAiDAL:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_new_result(self, place_id: int, language: LanguageAlpha2) -> GenAiResultsTable:
        result_db = GenAiResultsTable(
            place_id=place_id,
            summary="",
            language=language,
        )
        self.session.add(result_db)
        await self.session.commit()
        await self.session.refresh(result_db)
        return result_db

    async def update_new_ai_result(
        self,
        place_id: int,
        language: LanguageAlpha2,
        summary: str | None = None,
        text: str | None = None,
        audio_data: bytes | None = None,
        duration_seconds: float | None = None,
    ) -> GenAiResultsTable:
        """Atomically upsert only the supplied artifacts for one place/language row."""
        values: dict[str, object] = {
            "place_id": place_id,
            "language": language,
            "summary": "",
        }
        update_values: dict[str, object] = {}
        if text is not None:
            values["guide_text_speech"] = text
            update_values["guide_text_speech"] = text
        if audio_data is not None:
            values["guide_speech"] = audio_data
            update_values["guide_speech"] = audio_data
        if duration_seconds is not None:
            values["guide_duration_seconds"] = duration_seconds
            update_values["guide_duration_seconds"] = duration_seconds
        if summary is not None:
            cleaned = summary.strip()
            if cleaned:
                values["summary"] = cleaned
                update_values["summary"] = cleaned

        stmt = insert(GenAiResultsTable).values(**values)
        if update_values:
            stmt = stmt.on_conflict_do_update(
                index_elements=["place_id", "language"],
                index_where=col(GenAiResultsTable.deleted_at).is_(None),
                set_=update_values,
            )
        else:
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["place_id", "language"],
                index_where=col(GenAiResultsTable.deleted_at).is_(None),
            )
        await self.session.exec(stmt)
        await self.session.commit()
        existing = await self.get_result_by_place_id(place_id, language)
        if existing is None:
            # Soft-deleted history can hide the unique index; fall back to insert path.
            return await self.add_new_result(place_id, language)
        return existing

    async def get_guide_speech_result_by_place_id(
        self, place_id: int, language: LanguageAlpha2
    ) -> GenAiResultsTable | None:
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.language == language,
                col(GenAiResultsTable.deleted_at).is_(None),
                col(GenAiResultsTable.guide_speech).is_not(None),
            )
        )
        return result.first()

    async def is_guide_speech_ready(self, place_id: int, language: LanguageAlpha2) -> bool:
        """True when speech bytes exist, without transferring the MP3 into the process."""
        result = await self.session.exec(
            select(GenAiResultsTable.id).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.language == language,
                col(GenAiResultsTable.deleted_at).is_(None),
                col(GenAiResultsTable.guide_speech).is_not(None),
            )
        )
        return result.first() is not None

    async def get_result_by_place_id(self, place_id: int, language: LanguageAlpha2) -> GenAiResultsTable | None:
        logfire.info("Getting GenAI result by place ID and language", place_id=place_id, language=language)
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.language == language,
                col(GenAiResultsTable.deleted_at).is_(None),
            )
        )
        return result.first()

    async def get_completed_summary_by_place_id(
        self, place_id: int, language: LanguageAlpha2
    ) -> GenAiResultsTable | None:
        """Return a row only when written guide text is present and nonblank."""
        result = await self.get_result_by_place_id(place_id, language)
        if result is None:
            return None
        if not result.summary or not result.summary.strip():
            return None
        return result

    async def invalidate_result_by_place_id(self, place_id: int) -> int:
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                col(GenAiResultsTable.deleted_at).is_(None),
            )
        )
        rows = result.all()
        invalidated_count = 0
        for row in rows:
            row.deleted_at = datetime.now(UTC)
            self.session.add(row)
            invalidated_count += 1
        await self.session.commit()
        return invalidated_count
