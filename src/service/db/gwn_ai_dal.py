from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

import logfire
from pydantic_extra_types.language_code import LanguageAlpha2
from sqlmodel import select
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
        existing_result = await self.get_result_by_place_id(place_id, language)
        if not existing_result:
            existing_result = await self.add_new_result(place_id, language)
        if text:
            existing_result.guide_text_speech = text
        if audio_data:
            existing_result.guide_speech = audio_data
        if duration_seconds:
            existing_result.guide_duration_seconds = duration_seconds
        if summary:
            existing_result.summary = summary
        self.session.add(existing_result)
        await self.session.commit()
        await self.session.refresh(existing_result)
        return existing_result

    async def get_guide_speech_result_by_place_id(
        self, place_id: int, language: LanguageAlpha2
    ) -> GenAiResultsTable | None:
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.language == language,
                GenAiResultsTable.deleted_at.is_(None),  # type: ignore[union-attr]
                GenAiResultsTable.guide_speech.is_not(None),  # type: ignore[union-attr]
            )
        )
        return result.first()

    async def get_result_by_place_id(self, place_id: int, language: LanguageAlpha2) -> GenAiResultsTable | None:
        logfire.info("Getting GenAI result by place ID and language", place_id=place_id, language=language)
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.language == language,
                GenAiResultsTable.deleted_at.is_(None),  # type: ignore[union-attr]
            )
        )
        return result.first()

    async def invalidate_result_by_place_id(self, place_id: int) -> int:
        result = await self.session.exec(
            select(GenAiResultsTable).where(
                GenAiResultsTable.place_id == place_id,
                GenAiResultsTable.deleted_at.is_(None),  # type: ignore[union-attr]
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
